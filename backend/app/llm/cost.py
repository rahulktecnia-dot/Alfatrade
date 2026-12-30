from datetime import UTC, datetime, time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import IST, ist_now
from app.models.db import AgentRun

# Approximate INR cost per 1M tokens (input, output)
_PRICE_PER_1M_INR: dict[str, tuple[float, float]] = {
    "anthropic": (250.0, 1250.0),
    "gemini": (15.0, 60.0),
    "openai": (20.0, 80.0),
    "deepseek": (12.0, 25.0),
}


def estimate_cost_inr(provider: str, tokens_in: int, tokens_out: int) -> Decimal:
    """Estimate call cost in INR from token counts."""
    in_rate, out_rate = _PRICE_PER_1M_INR.get(provider.lower(), (50.0, 150.0))
    cost = (tokens_in / 1_000_000.0) * in_rate + (tokens_out / 1_000_000.0) * out_rate
    return Decimal(f"{cost:.4f}")


def get_today_llm_spend_inr(db: Session) -> float:
    """Sum today's (IST) recorded LLM cost in INR from agent_runs."""
    today_ist = ist_now().date()
    start_ist = datetime.combine(today_ist, time.min, tzinfo=IST)
    start_utc = start_ist.astimezone(UTC)
    total = db.scalar(
        select(func.coalesce(func.sum(AgentRun.cost_inr), 0)).where(
            AgentRun.created_at >= start_utc
        )
    )
    return float(total or 0.0)


def check_daily_budget(db: Session, daily_budget_inr: float) -> bool:
    """Return True if today's spend is strictly below the daily budget cap."""
    return get_today_llm_spend_inr(db) < daily_budget_inr
