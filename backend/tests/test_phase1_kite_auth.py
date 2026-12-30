from datetime import timedelta

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.core.config import Settings
from app.data.kite_auth import (
    TokenException,
    exchange_kite_request_token,
    get_active_kite_access_token,
    get_kite_login_url,
    handle_kite_token_exception,
)
from app.models.db import AuditLog, KiteSession
from app.orchestrator.state import get_system_state


class FakeKiteClient:
    def login_url(self) -> str:
        return "https://kite.zerodha.com/connect/login?v=3&api_key=fake"

    def generate_session(self, request_token: str, api_secret: str) -> dict[str, str]:
        if request_token == "expired_token":
            raise TokenException("Token is invalid or has expired.")
        return {"access_token": f"access-{request_token}", "user_id": "AB1234"}


def test_kite_login_and_encrypted_session(
    db_session: Session,
    test_settings: Settings,
) -> None:
    cfg = test_settings.model_copy(
        update={"kite_api_key": "fake_key", "kite_api_secret": "fake_secret"}
    )
    fake = FakeKiteClient()

    assert "kite.zerodha.com" in get_kite_login_url(settings=cfg, kite_client=fake)

    session_row = exchange_kite_request_token(
        db=db_session,
        request_token="req123",
        settings=cfg,
        kite_client=fake,
    )
    assert session_row.user_id == "AB1234"
    assert b"access-req123" not in session_row.access_token_enc

    token = get_active_kite_access_token(db_session, settings=cfg)
    assert token == "access-req123"

    # Expired session returns None
    row = db_session.scalar(select(KiteSession).limit(1))
    assert row is not None
    row.expires_at = utc_now() - timedelta(minutes=5)
    db_session.commit()
    assert get_active_kite_access_token(db_session, settings=cfg) is None


def test_token_exception_locks_system(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    handle_kite_token_exception(db_session, TokenException("Token expired"))
    state = get_system_state(db_session)
    assert state.status == "LOCKED"
    assert state.reason is not None and "expired" in state.reason.lower()

    logs = db_session.scalars(select(AuditLog)).all()
    assert any(entry.action == "system.state.locked" for entry in logs)

    code = pyotp.TOTP(test_settings.totp_secret).now()
    jwt_token = client.post(
        "/api/auth/login",
        json={"password": "CorrectHorseBatteryStaple!", "totp_code": code},
    ).json()["access_token"]

    status_resp = client.get(
        "/api/system/status",
        headers={"Authorization": f"Bearer {jwt_token}"},
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "LOCKED"
    assert status_resp.json()["lock_reason"] is not None
