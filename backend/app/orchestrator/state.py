from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.clock import utc_now
from app.models.db import Setting

SystemStatusLiteral = Literal["OK", "LOCKED", "KILLED"]
SYSTEM_STATE_KEY = "system_state"


class SystemState(BaseModel):
    status: SystemStatusLiteral = "OK"
    reason: str | None = None
    updated_at: str | None = None


def get_system_state(db: Session) -> SystemState:
    """Read persisted system state from settings table (defaults to OK)."""
    row = db.get(Setting, SYSTEM_STATE_KEY)
    if row is None or not isinstance(row.value, dict):
        return SystemState(status="OK")
    return SystemState.model_validate(row.value)


def set_system_state(
    db: Session,
    status: SystemStatusLiteral,
    reason: str | None = None,
    actor: str = "system",
) -> SystemState:
    """Persist system state transition and record an audit_log entry."""
    state = SystemState(
        status=status,
        reason=reason,
        updated_at=utc_now().isoformat(),
    )
    row = db.get(Setting, SYSTEM_STATE_KEY)
    if row is None:
        row = Setting(key=SYSTEM_STATE_KEY, value=state.model_dump())
        db.add(row)
    else:
        row.value = state.model_dump()

    write_audit(
        db,
        actor=actor,
        action=f"system.state.{status.lower()}",
        details={"reason": reason},
    )
    db.commit()
    return state


def lock_system(db: Session, reason: str, actor: str = "system") -> SystemState:
    """Transition system to LOCKED unless already KILLED."""
    current = get_system_state(db)
    if current.status == "KILLED":
        return current
    return set_system_state(db, "LOCKED", reason=reason, actor=actor)
