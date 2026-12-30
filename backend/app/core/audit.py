from typing import Any

from sqlalchemy.orm import Session

from app.models.db import AuditLog


def write_audit(
    db: Session,
    actor: str,
    action: str,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an immutable entry to audit_log (BUILD_SPEC Rule 13)."""
    entry = AuditLog(actor=actor, action=action, details=details or {})
    db.add(entry)
    db.flush()
    return entry
