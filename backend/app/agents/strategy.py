import uuid
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.base import BaseAgent
from app.core.config import Settings
from app.llm.gateway import LLMOutputError, generate
from app.llm.providers import LLMProviderAdapter
from app.models.schemas import TradePlan


class StrategyDecision(BaseModel):
    action: Literal["TRADE", "NO_TRADE"]
    plan: TradePlan | None = None
    reason: str = ""


class StrategyAgent(BaseAgent):
    agent_name = "strategy"
    prompt_file = "strategy.md"
    default_provider = "anthropic"

    async def decide(
        self,
        context: dict[str, Any],
        data: dict[str, Any],
        untrusted_texts: list[str] | None = None,
        run_id: uuid.UUID | None = None,
        db: Session | None = None,
        settings: Settings | None = None,
        fallback_chain: list[tuple[str, str | None]] | None = None,
        adapter_overrides: dict[str, LLMProviderAdapter] | None = None,
    ) -> StrategyDecision:
        effective_run_id = run_id or uuid.uuid4()
        provider, model, temperature, enabled, prompt_version = self.resolve_config(db)
        if not enabled:
            return StrategyDecision(action="NO_TRADE", reason="Strategy agent disabled")

        messages = self.build_messages(
            context=context,
            data=data,
            untrusted_texts=untrusted_texts,
            prompt_version=prompt_version,
            schema_hint=StrategyDecision.model_json_schema(),
        )
        try:
            return await generate(
                agent=self.agent_name,
                messages=messages,
                schema=StrategyDecision,
                provider=provider,
                model=model,
                temperature=temperature,
                fallback_chain=fallback_chain,
                db=db,
                settings=settings,
                run_id=effective_run_id,
                adapter_overrides=adapter_overrides,
            )
        except LLMOutputError as exc:
            return StrategyDecision(action="NO_TRADE", reason=str(exc))
