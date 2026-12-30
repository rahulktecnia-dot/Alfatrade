from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.backtest.engine import run_backtest

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


class BacktestRequest(BaseModel):
    candles: list[dict[str, Any]]
    starting_capital: float = Field(default=500_000.0, gt=0)
    risk_pct: float = Field(default=1.0, gt=0, le=5.0)


@router.post("/run")
def execute_backtest(
    payload: BacktestRequest,
    _: str = Depends(get_current_user),
) -> dict[str, Any]:
    df = pd.DataFrame(payload.candles)
    result = run_backtest(
        df=df,
        starting_capital=payload.starting_capital,
        risk_pct=payload.risk_pct,
    )
    result["warning"] = "Backtest results are historical simulations and do not guarantee future returns."
    return result
