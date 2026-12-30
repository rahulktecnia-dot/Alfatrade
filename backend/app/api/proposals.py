import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.broker.execution_service import ExecutionGuardError, ExecutionService
from app.core.audit import write_audit
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.models.db import Proposal
from app.notify.telegram import send_telegram_message

router = APIRouter(prefix="/api/proposals", tags=["proposals"])


@router.get("")
def list_proposals(
    status_filter: str | None = Query(default=None, alias="status"),
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(Proposal).order_by(desc(Proposal.created_at))
    if status_filter:
        stmt = stmt.where(Proposal.status == status_filter.upper())
    rows = db.scalars(stmt.limit(100)).all()
    return [
        {
            "id": str(p.id),
            "instrument": p.instrument,
            "segment": p.segment,
            "side": p.side,
            "product": p.product,
            "order_type": p.order_type,
            "entry_price": float(p.entry_price),
            "stop_loss": float(p.stop_loss),
            "targets": p.targets,
            "qty": p.qty,
            "lots": p.lots,
            "max_loss_inr": float(p.max_loss_inr),
            "risk_pct": float(p.risk_pct),
            "risk_reward": float(p.risk_reward),
            "confidence": p.confidence,
            "status": p.status,
            "mode": p.mode,
            "valid_until": p.valid_until.isoformat(),
            "rationale": p.rationale,
        }
        for p in rows
    ]


@router.post("/{proposal_id}/approve")
async def approve_proposal(
    proposal_id: uuid.UUID,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    if proposal.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Proposal already {proposal.status}",
        )

    proposal.status = "APPROVED"
    write_audit(db, actor=current_user, action="proposal.approved", details={"proposal_id": str(proposal_id)})
    db.commit()

    try:
        order = await ExecutionService.place_order(
            db=db,
            proposal_id=proposal_id,
            settings=settings,
            approved_by_user=True,
            actor=current_user,
        )
    except ExecutionGuardError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await send_telegram_message(
        f"Order placed ({order.mode}): {order.side} {order.qty} {order.tradingsymbol} @ {order.avg_price}",
        db=db,
        settings=settings,
    )
    return {"status": "EXECUTED", "order_id": str(order.id), "kite_order_id": order.kite_order_id}


@router.post("/{proposal_id}/reject")
def reject_proposal(
    proposal_id: uuid.UUID,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    proposal.status = "REJECTED"
    write_audit(db, actor=current_user, action="proposal.rejected", details={"proposal_id": str(proposal_id)})
    db.commit()
    return {"status": "REJECTED", "proposal_id": str(proposal_id)}
