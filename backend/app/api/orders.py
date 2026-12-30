from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.broker.paper_broker import paper_broker
from app.core.db import get_db
from app.models.db import Order, Trade

router = APIRouter(prefix="/api", tags=["orders"])


@router.get("/orders")
def list_orders(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(Order).order_by(desc(Order.created_at)).limit(100)).all()
    return [
        {
            "id": str(o.id),
            "proposal_id": str(o.proposal_id),
            "kite_order_id": o.kite_order_id,
            "tag": o.tag,
            "tradingsymbol": o.tradingsymbol,
            "exchange": o.exchange,
            "side": o.side,
            "qty": o.qty,
            "order_type": o.order_type,
            "product": o.product,
            "status": o.status,
            "filled_qty": o.filled_qty,
            "avg_price": float(o.avg_price or 0),
            "mode": o.mode,
            "role": o.role,
        }
        for o in rows
    ]


@router.get("/positions")
async def list_positions(_: str = Depends(get_current_user)) -> list[dict[str, Any]]:
    positions = await paper_broker.positions()
    return [
        {
            "exchange": p.exchange,
            "tradingsymbol": p.tradingsymbol,
            "product": p.product,
            "quantity": p.quantity,
            "avg_price": float(p.avg_price),
            "last_price": float(p.last_price),
            "pnl": float(p.pnl),
        }
        for p in positions
    ]


@router.get("/trades")
def list_trades(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(Trade).order_by(desc(Trade.exit_time)).limit(100)).all()
    return [
        {
            "id": str(t.id),
            "proposal_id": str(t.proposal_id),
            "entry_px": float(t.entry_px or 0),
            "exit_px": float(t.exit_px or 0),
            "qty": t.qty,
            "pnl": float(t.pnl or 0),
            "charges": float(t.charges or 0),
            "r_multiple": t.r_multiple,
            "exit_reason": t.exit_reason,
            "mode": t.mode,
        }
        for t in rows
    ]
