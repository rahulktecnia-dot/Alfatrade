from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.journal.analytics import compute_performance
from app.models.db import Trade

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/performance")
def performance_report(
    mode: str | None = None,
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(Trade).order_by(Trade.exit_time)
    if mode:
        stmt = stmt.where(Trade.mode == mode)
    trades = list(db.scalars(stmt).all())
    return compute_performance(trades)


@router.get("/weekly-review")
def weekly_review(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    trades = list(db.scalars(select(Trade).order_by(Trade.exit_time)).all())
    perf = compute_performance(trades)
    return {
        "summary": perf,
        "highlights": [
            f"Total trades: {perf['total_trades']}",
            f"Win rate: {perf['win_rate']}%",
            f"Net P&L: ₹{perf['net_pnl']:.2f}",
        ],
    }
