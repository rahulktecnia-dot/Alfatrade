from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.orchestrator.pipeline import run_analysis_pipeline

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


class AnalysisRunRequest(BaseModel):
    instrument: str
    market_data: dict[str, Any] = {}
    untrusted_news: list[str] = []


@router.post("/run")
async def trigger_analysis(
    payload: AnalysisRunRequest,
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Run the Phase 2 analysis-only pipeline (no order placement)."""
    result = await run_analysis_pipeline(
        instrument=payload.instrument,
        market_data=payload.market_data,
        untrusted_news=payload.untrusted_news,
        db=db,
        settings=settings,
    )
    return {
        "run_id": str(result.run_id),
        "instrument": result.instrument,
        "status": result.status,
        "reason": result.reason,
        "agent_outputs": {
            k: v.model_dump(mode="json") for k, v in result.agent_outputs.items()
        },
        "trade_plan": result.trade_plan.model_dump(mode="json") if result.trade_plan else None,
        "risk_advice": result.risk_advice.model_dump(mode="json") if result.risk_advice else None,
    }
