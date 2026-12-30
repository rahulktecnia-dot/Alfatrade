import logging

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.logging import JsonFormatter, SecretRedactionFilter, redact_secrets
from app.core.security import decrypt_secret, encrypt_secret
from app.models.db import AuditLog


def test_safety_defaults() -> None:
    defaults = Settings()
    assert defaults.mode == "paper"
    assert defaults.auto_mode_enabled is False


def test_health_is_public(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "timestamp_ist" in body


def test_system_status_requires_auth(client: TestClient) -> None:
    resp = client.get("/api/system/status")
    assert resp.status_code == 401


def test_login_totp_and_system_status(
    client: TestClient,
    test_settings: Settings,
    db_session: Session,
) -> None:
    code = pyotp.TOTP(test_settings.totp_secret).now()
    login_resp = client.post(
        "/api/auth/login",
        json={"password": "CorrectHorseBatteryStaple!", "totp_code": code},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    status_resp = client.get(
        "/api/system/status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["mode"] == "paper"
    assert data["auto_mode_enabled"] is False
    assert data["status"] == "OK"

    logs = db_session.scalars(select(AuditLog)).all()
    assert any(entry.action == "auth.login_success" for entry in logs)


def test_login_rejects_bad_totp_and_audits(
    client: TestClient,
    db_session: Session,
) -> None:
    resp = client.post(
        "/api/auth/login",
        json={"password": "CorrectHorseBatteryStaple!", "totp_code": "000000"},
    )
    assert resp.status_code == 401
    logs = db_session.scalars(select(AuditLog)).all()
    assert any(entry.action == "auth.login_failed" for entry in logs)


def test_login_rate_limit(client: TestClient) -> None:
    for _ in range(5):
        resp = client.post(
            "/api/auth/login",
            json={"password": "wrong-password", "totp_code": "000000"},
        )
        assert resp.status_code == 401

    limited = client.post(
        "/api/auth/login",
        json={"password": "wrong-password", "totp_code": "000000"},
    )
    assert limited.status_code == 429


def test_encryption_round_trip(test_settings: Settings) -> None:
    ciphertext = encrypt_secret("kite-access-token-xyz", settings=test_settings)
    assert b"kite-access-token-xyz" not in ciphertext
    assert decrypt_secret(ciphertext, settings=test_settings) == "kite-access-token-xyz"


def test_secrets_never_logged() -> None:
    scrubbed = redact_secrets(
        "Authorization: Bearer abcdef123456 api_key=mysecret123 sk-ant-secret999999",
        extra_secrets=["my-custom-secret"],
    )
    assert "abcdef123456" not in scrubbed
    assert "mysecret123" not in scrubbed
    assert "sk-ant-secret999999" not in scrubbed

    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Token Bearer topsecret987654",
        args=(),
        exc_info=None,
    )
    SecretRedactionFilter().filter(record)
    formatted = JsonFormatter().format(record)
    assert "topsecret987654" not in formatted
    assert "[REDACTED]" in formatted
