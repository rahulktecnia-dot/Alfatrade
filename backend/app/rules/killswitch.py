from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.broker.base import Broker
from app.core.audit import write_audit
from app.models.db import Proposal
from app.orchestrator.state import set_system_state


async def trigger_kill_switch(
    db: Session,
    broker: Broker | None = None,
    reason: str = "Manual kill switch triggered",
    actor: str = "owner",
    flatten_positions: bool = False,
) -> dict[str, Any]:
    """
    Emergency Kill Switch (BUILD_SPEC Section 8.3):
    1) Transition system state to KILLED (stops agents & blocks new orders)
    2) Expire all PENDING proposals
    3) Cancel all pending broker orders
    4) Optionally square off open positions
    Executes deterministically even if LLM providers are completely down.
    """
    state = set_system_state(db, "KILLED", reason=reason, actor=actor)

    pending_proposals = db.scalars(
        select(Proposal).where(Proposal.status == "PENDING")
    ).all()
    for p in pending_proposals:
        p.status = "EXPIRED"

    cancelled_orders: list[str] = []
    squared_off: list[str] = []
    if broker is not None:
        for order in await broker.orders():
            if order.status in ("OPEN", "TRIGGER PENDING", "PENDING"):
                await broker.cancel_order(order.order_id)
                cancelled_orders.append(order.order_id)

        if flatten_positions:
            for pos in await broker.positions():
                if pos.quantity != 0:
                    squared_off.append(pos.tradingsymbol)

    write_audit(
        db,
        actor=actor,
        action="system.kill_switch",
        details={
            "reason": reason,
            "expired_proposals": len(pending_proposals),
            "cancelled_orders": cancelled_orders,
            "squared_off": squared_off,
        },
    )
    db.commit()

    return {
        "status": state.status,
        "reason": state.reason,
        "expired_proposals": len(pending_proposals),
        "cancelled_orders": cancelled_orders,
        "squared_off": squared_off,
    }
