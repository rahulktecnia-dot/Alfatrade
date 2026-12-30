import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.agents.derivatives import DerivativesAgent
from app.agents.market_analyst import MarketAnalystAgent
from app.agents.risk_advisor import RiskAdvisorAgent
from app.agents.sanity import SanityValidationError, sanitize_and_validate
from app.agents.strategy import StrategyAgent
from app.agents.technical import TechnicalAgent
from app.core.audit import write_audit
from app.core.clock import ist_now
from app.core.config import Settings
from app.data.instruments import InstrumentStore, instrument_store
from app.llm.providers import LLMProviderAdapter
from app.models.schemas import AgentOutput, TradePlan
from app.orchestrator.state import get_system_state


@dataclass
class AnalysisPipelineResult:
    run_id: uuid.UUID
    instrument: str
    status: str  # "TRADE_PLAN" | "NO_TRADE" | "ABORTED"
    reason: str = ""
    agent_outputs: dict[str, AgentOutput] = field(default_factory=dict)
    trade_plan: TradePlan | None = None
    risk_advice: AgentOutput | None = None


async def run_analysis_pipeline(
    instrument: str,
    market_data: dict[str, Any],
    untrusted_news: list[str] | None = None,
    db: Session | None = None,
    settings: Settings | None = None,
    store: InstrumentStore | None = None,
    require_ok_state: bool = True,
    fallback_chain: list[tuple[str, str | None]] | None = None,
    adapter_overrides: dict[str, LLMProviderAdapter] | None = None,
) -> AnalysisPipelineResult:
    """
    Phase 2 analysis-only pipeline (steps 0..6, no order placement):
    0. Preflight (system state OK)
    1. Parallel: MarketAnalyst, Technical, Derivatives
    2. Strategy -> TradePlan | NO_TRADE
    3. Deterministic sanity validation
    4. RiskAdvisor (advisory)
    """
    run_id = uuid.uuid4()
    if require_ok_state and db is not None:
        state = get_system_state(db)
        if state.status != "OK":
            return AnalysisPipelineResult(
                run_id=run_id,
                instrument=instrument,
                status="ABORTED",
                reason=f"System state is {state.status}: {state.reason}",
            )

    context = {
        "time_ist": ist_now().isoformat(),
        "instrument": instrument,
        "mode": settings.mode if settings else "paper",
    }

    market_agent = MarketAnalystAgent()
    tech_agent = TechnicalAgent()
    deriv_agent = DerivativesAgent()
    strategy_agent = StrategyAgent()
    risk_agent = RiskAdvisorAgent()

    # Step 2: Parallel analysis agents
    m_out, t_out, d_out = await asyncio.gather(
        market_agent.run(
            instrument=instrument,
            context=context,
            data=market_data.get("macro", {}),
            untrusted_texts=untrusted_news,
            run_id=run_id,
            db=db,
            settings=settings,
            fallback_chain=fallback_chain,
            adapter_overrides=adapter_overrides,
        ),
        tech_agent.run(
            instrument=instrument,
            context=context,
            data=market_data.get("technical", {}),
            untrusted_texts=None,
            run_id=run_id,
            db=db,
            settings=settings,
            fallback_chain=fallback_chain,
            adapter_overrides=adapter_overrides,
        ),
        deriv_agent.run(
            instrument=instrument,
            context=context,
            data=market_data.get("derivatives", {}),
            untrusted_texts=None,
            run_id=run_id,
            db=db,
            settings=settings,
            fallback_chain=fallback_chain,
            adapter_overrides=adapter_overrides,
        ),
    )

    outputs = {
        "market_analyst": m_out,
        "technical": t_out,
        "derivatives": d_out,
    }

    # Step 3: Strategy synthesis
    decision = await strategy_agent.decide(
        context=context,
        data={
            "agent_outputs": {k: v.model_dump(mode="json") for k, v in outputs.items()},
            "market_snapshot": market_data.get("technical", {}),
        },
        untrusted_texts=untrusted_news,
        run_id=run_id,
        db=db,
        settings=settings,
        fallback_chain=fallback_chain,
        adapter_overrides=adapter_overrides,
    )

    if decision.action != "TRADE" or decision.plan is None:
        return AnalysisPipelineResult(
            run_id=run_id,
            instrument=instrument,
            status="NO_TRADE",
            reason=decision.reason or "Strategy returned NO_TRADE",
            agent_outputs=outputs,
        )

    # Step 4: Deterministic sanity validation
    try:
        validated_plan, _ = sanitize_and_validate(
            decision.plan,
            store=store or instrument_store,
            day_low=market_data.get("day_low"),
            day_high=market_data.get("day_high"),
        )
    except SanityValidationError as exc:
        return AnalysisPipelineResult(
            run_id=run_id,
            instrument=instrument,
            status="NO_TRADE",
            reason=f"Sanity check rejected plan: {exc}",
            agent_outputs=outputs,
        )

    # Step 5: Advisory risk review (non-blocking)
    risk_advice = await risk_agent.run(
        instrument=instrument,
        context=context,
        data={"trade_plan": validated_plan.model_dump(mode="json")},
        run_id=run_id,
        db=db,
        settings=settings,
        fallback_chain=fallback_chain,
        adapter_overrides=adapter_overrides,
    )

    if db is not None:
        write_audit(
            db,
            actor="system",
            action="analysis.completed",
            details={
                "run_id": str(run_id),
                "instrument": instrument,
                "status": "TRADE_PLAN",
            },
        )
        db.commit()

    return AnalysisPipelineResult(
        run_id=run_id,
        instrument=instrument,
        status="TRADE_PLAN",
        agent_outputs=outputs,
        trade_plan=validated_plan,
        risk_advice=risk_advice,
    )
