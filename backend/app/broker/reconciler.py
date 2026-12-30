from typing import Any

from sqlalchemy.orm import Session

from app.broker.base import Broker
from app.core.audit import write_audit
from app.models.db import PositionsSnapshot
from app.orchestrator.state import lock_system


async def reconcile_positions(
    db: Session,
    broker: Broker,
    expected_quantities: dict[str, int],
) -> dict[str, Any]:
    """
    Compare internal expected position quantities (e.g. {"NSE:RELIANCE": 10})
    against broker.positions(). Any mismatch immediately locks the system.
    """
    broker_positions = await broker.positions()
    actual_quantities: dict[str, int] = {
        f"{p.exchange}:{p.tradingsymbol}": p.quantity
        for p in broker_positions
        if p.quantity != 0
    }

    db.add(PositionsSnapshot(data={"expected": expected_quantities, "actual": actual_quantities}))

    mismatches: list[dict[str, Any]] = []
    all_symbols = sorted(set(expected_quantities.keys()) | set(actual_quantities.keys()))
    for sym in all_symbols:
        exp = expected_quantities.get(sym, 0)
        act = actual_quantities.get(sym, 0)
        if exp != act:
            mismatches.append({"symbol": sym, "expected": exp, "actual": act})

    if mismatches:
        lock_system(
            db,
            reason=f"Position reconciliation mismatch: {mismatches}",
            actor="reconciler",
        )
        write_audit(
            db,
            actor="reconciler",
            action="reconcile.mismatch",
            details={"mismatches": mismatches},
        )
        db.commit()
        return {"matched": False, "mismatches": mismatches}

    db.commit()
    return {"matched": True, "mismatches": []}
