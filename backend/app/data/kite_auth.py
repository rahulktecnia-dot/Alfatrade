from datetime import datetime, timedelta
from typing import Any, Protocol

from kiteconnect import KiteConnect
from kiteconnect.exceptions import TokenException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.clock import IST, UTC_TZ, ist_now, utc_now
from app.core.config import Settings, get_settings
from app.core.security import decrypt_secret, encrypt_secret
from app.models.db import KiteSession
from app.orchestrator.state import lock_system


class KiteClientProtocol(Protocol):
    """Minimal protocol for KiteConnect auth operations (supports mocking)."""

    def login_url(self) -> str: ...
    def generate_session(self, request_token: str, api_secret: str) -> dict[str, Any]: ...


def compute_kite_token_expiry(now: datetime | None = None) -> datetime:
    """Kite access tokens expire daily around 06:00 IST."""
    current_ist = (now or ist_now()).astimezone(IST)
    today_6am = current_ist.replace(hour=6, minute=0, second=0, microsecond=0)
    expiry_ist = today_6am + timedelta(days=1) if current_ist >= today_6am else today_6am
    return expiry_ist.astimezone(UTC_TZ)


def get_kite_client(settings: Settings | None = None) -> KiteConnect:
    """Create a KiteConnect client configured with API key."""
    cfg = settings or get_settings()
    if not cfg.kite_api_key:
        raise ValueError("KITE_API_KEY is not configured")
    return KiteConnect(api_key=cfg.kite_api_key)


def get_kite_login_url(
    settings: Settings | None = None,
    kite_client: KiteClientProtocol | None = None,
) -> str:
    """Return the Zerodha Kite login URL."""
    client = kite_client or get_kite_client(settings)
    return str(client.login_url())


def exchange_kite_request_token(
    db: Session,
    request_token: str,
    settings: Settings | None = None,
    kite_client: KiteClientProtocol | None = None,
) -> KiteSession:
    """Exchange request_token for access_token, encrypt, and persist in kite_session."""
    cfg = settings or get_settings()
    if not cfg.kite_api_secret:
        raise ValueError("KITE_API_SECRET is not configured")

    client = kite_client or get_kite_client(cfg)
    session_data = client.generate_session(request_token, api_secret=cfg.kite_api_secret)
    access_token = str(session_data["access_token"])
    user_id = str(session_data.get("user_id", "")) or None

    encrypted = encrypt_secret(access_token, settings=cfg)
    expires_at = compute_kite_token_expiry()

    row = KiteSession(
        user_id=user_id,
        access_token_enc=encrypted,
        expires_at=expires_at,
    )
    db.add(row)
    write_audit(
        db,
        actor="owner",
        action="kite.session.created",
        details={"user_id": user_id, "expires_at": expires_at.isoformat()},
    )
    db.commit()
    db.refresh(row)
    return row


def get_active_kite_access_token(
    db: Session,
    settings: Settings | None = None,
) -> str | None:
    """Return decrypted active Kite access token, or None if missing/expired."""
    cfg = settings or get_settings()
    row = db.scalar(select(KiteSession).order_by(desc(KiteSession.id)).limit(1))
    if row is None:
        return None
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC_TZ)
    if expires_at <= utc_now():
        return None
    return decrypt_secret(row.access_token_enc, settings=cfg)


def handle_kite_token_exception(
    db: Session,
    exc: Exception | None = None,
    reason: str = "Kite session expired — login again",
) -> None:
    """Lock the system on TokenException so no further trading/polling runs."""
    detail = f"{reason}: {exc}" if exc else reason
    lock_system(db, reason=detail, actor="system")


__all__ = [
    "TokenException",
    "compute_kite_token_expiry",
    "exchange_kite_request_token",
    "get_active_kite_access_token",
    "get_kite_login_url",
    "handle_kite_token_exception",
]
