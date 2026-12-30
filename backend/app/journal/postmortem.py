import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.db import JournalEntry, Proposal, Trade


def create_trade_postmortem(
    db: Session,
    trade: Trade,
    proposal: Proposal | None = None,
    user_notes: str | None = None,
    emotion_tag: str | None = None,
) -> JournalEntry:
    """Create a structured post-mortem journal entry for a closed trade."""
    pnl_val = float(trade.pnl or 0)
    r_mult = float(trade.r_multiple or 0)
    adherence = 1.0 if trade.exit_reason in ("TARGET_HIT", "SL_HIT", "MIS_SQUAREOFF") else 0.7
    mistakes: list[str] = []
    if trade.exit_reason == "MANUAL_PANIC":
        mistakes.append("Exited manually before planned level")

    summary: dict[str, Any] = {
        "instrument": proposal.instrument if proposal else "UNKNOWN",
        "exit_reason": trade.exit_reason,
        "pnl_inr": pnl_val,
        "r_multiple": r_mult,
        "plan_adherence": adherence,
        "lesson": (
            "Executed according to plan; review R-multiple distribution."
            if not mistakes
            else "Stick to planned stop-loss and target levels."
        ),
    }

    entry = JournalEntry(
        id=uuid.uuid4(),
        trade_id=trade.id,
        ai_postmortem=summary,
        user_notes=user_notes,
        emotion_tag=emotion_tag,
        plan_adherence=adherence,
        mistakes=mistakes,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
