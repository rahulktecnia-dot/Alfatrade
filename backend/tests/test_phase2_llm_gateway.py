import json
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.llm.gateway import LLMOutputError, generate
from app.llm.providers import RawLLMResponse
from app.models.db import AgentRun
from app.models.schemas import AgentOutput


class FakeAdapter:
    def __init__(self, responses: list[str], fail: bool = False) -> None:
        self._responses = list(responses)
        self._fail = fail
        self.calls = 0

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        api_key: str,
        temperature: float = 0.2,
        timeout: int = 30,
    ) -> RawLLMResponse:
        self.calls += 1
        if self._fail:
            raise RuntimeError("Simulated provider outage")
        text = self._responses.pop(0) if self._responses else "{}"
        return RawLLMResponse(text=text, tokens_in=100, tokens_out=50)


def _valid_agent_json(agent: str = "technical") -> str:
    return json.dumps(
        {
            "agent": agent,
            "run_id": str(uuid.uuid4()),
            "instrument": "NSE:RELIANCE",
            "verdict": "BULLISH",
            "confidence": 0.72,
            "key_points": ["Price above 20 EMA"],
            "data_used": ["candles_15m", "ema_20"],
            "warnings": [],
        }
    )


async def test_gateway_works_across_all_four_providers(
    db_session: Session,
    test_settings: Settings,
) -> None:
    cfg = test_settings.model_copy(
        update={
            "anthropic_api_key": "sk-ant-key",
            "google_api_key": "AIza-gem-key",
            "openai_api_key": "sk-openai-key",
            "deepseek_api_key": "sk-deepseek-key",
        }
    )
    for prov in ("anthropic", "gemini", "openai", "deepseek"):
        fake = FakeAdapter([_valid_agent_json()])
        out = await generate(
            agent="technical",
            messages=[{"role": "user", "content": "analyse"}],
            schema=AgentOutput,
            provider=prov,
            db=db_session,
            settings=cfg,
            adapter_overrides={prov: fake},
        )
        assert out.verdict == "BULLISH"
        assert fake.calls == 1

    runs = db_session.scalars(select(AgentRun)).all()
    assert len(runs) == 4


async def test_gateway_repair_retry_then_fail_closed(
    db_session: Session,
    test_settings: Settings,
) -> None:
    # 1) Repair succeeds on second attempt
    repair_ok = FakeAdapter(["not-json", _valid_agent_json()])
    out = await generate(
        agent="technical",
        messages=[{"role": "user", "content": "analyse"}],
        schema=AgentOutput,
        provider="openai",
        db=db_session,
        settings=test_settings.model_copy(update={"openai_api_key": "sk-test"}),
        adapter_overrides={"openai": repair_ok},
    )
    assert out.verdict == "BULLISH"
    assert repair_ok.calls == 2

    # 2) Both attempts invalid -> raises LLMOutputError
    always_bad = FakeAdapter(["garbage", "still garbage"])
    with pytest.raises(LLMOutputError):
        await generate(
            agent="technical",
            messages=[{"role": "user", "content": "analyse"}],
            schema=AgentOutput,
            provider="openai",
            db=db_session,
            settings=test_settings.model_copy(update={"openai_api_key": "sk-test"}),
            adapter_overrides={"openai": always_bad},
        )


async def test_gateway_fallback_chain_and_budget_cap(
    db_session: Session,
    test_settings: Settings,
) -> None:
    cfg = test_settings.model_copy(
        update={
            "anthropic_api_key": "sk-ant",
            "google_api_key": "AIza-gem",
            "llm_daily_budget_inr": 100.0,
        }
    )
    failing_primary = FakeAdapter([], fail=True)
    healthy_fallback = FakeAdapter([_valid_agent_json()])

    out = await generate(
        agent="technical",
        messages=[{"role": "user", "content": "analyse"}],
        schema=AgentOutput,
        provider="anthropic",
        fallback_chain=[("gemini", None)],
        db=db_session,
        settings=cfg,
        adapter_overrides={"anthropic": failing_primary, "gemini": healthy_fallback},
    )
    assert out.verdict == "BULLISH"

    # Exhaust daily budget cap
    db_session.add(
        AgentRun(
            id=uuid.uuid4(),
            run_id=uuid.uuid4(),
            agent_name="test",
            cost_inr=Decimal("150.0000"),
            status="OK",
        )
    )
    db_session.commit()

    with pytest.raises(LLMOutputError, match="budget"):
        await generate(
            agent="technical",
            messages=[{"role": "user", "content": "analyse"}],
            schema=AgentOutput,
            provider="gemini",
            db=db_session,
            settings=cfg,
            adapter_overrides={"gemini": healthy_fallback},
        )
