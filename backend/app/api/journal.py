import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.journal.postmortem import create_trade_postmortem
from app.models.db import JournalEntry, Proposal, Trade

router = APIRouter(prefix="/api/journal", tags=["journal"])


class JournalNoteRequest(BaseModel):
    user_notes: str | None = None
    emotion_tag: str | None = None


@router.get("")
def list_journal(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(JournalEntry).order_by(desc(JournalEntry.created_at)).limit(100)).all()
    return [
        {
            "id": str(j.id),
            "trade_id": str(j.trade_id),
            "ai_postmortem": j.ai_postmortem,
            "user_notes": j.user_notes,
            "emotion_tag": j.emotion_tag,
            "plan_adherence": j.plan_adherence,
            "mistakes": j.mistakes or [],
            "created_at": j.created_at.isoformat() if j.created_at else None,
        }
        for j in rows
    ]


@router.post("/{trade_id}")
def upsert_journal(
    trade_id: uuid.UUID,
    payload: JournalNoteRequest,
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trade not found")

    existing = db.scalar(select(JournalEntry).where(JournalEntry.trade_id == trade_id))
    if existing is not None:
        if payload.user_notes is not None:
            existing.user_notes = payload.user_notes
        if payload.emotion_tag is not None:
            existing.emotion_tag = payload.emotion_tag
        db.commit()
        return {"id": str(existing.id), "trade_id": str(trade_id)}

    proposal = db.get(Proposal, trade.proposal_id)
    entry = create_trade_postmortem(
        db=db,
        trade=trade,
        proposal=proposal,
        user_notes=payload.user_notes,
        emotion_tag=payload.emotion_tag,
    )
    return {"id": str(entry.id), "trade_id": str(trade_id)}
