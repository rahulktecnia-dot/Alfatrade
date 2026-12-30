import base64
import hashlib
from datetime import timedelta
from typing import Any

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet

from app.core.clock import utc_now
from app.core.config import Settings, get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    if not password_hash:
        return False
    try:
        return _ph.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def verify_totp(code: str, totp_secret: str) -> bool:
    """Verify a 6-digit TOTP code with +/- 1 window tolerance."""
    if not totp_secret or not code:
        return False
    totp = pyotp.TOTP(totp_secret.strip())
    return bool(totp.verify(code.strip(), valid_window=1))


def create_access_token(
    subject: str,
    settings: Settings | None = None,
    expires_minutes: int | None = None,
) -> str:
    """Create a signed JWT access token."""
    cfg = settings or get_settings()
    ttl = expires_minutes if expires_minutes is not None else cfg.jwt_expire_minutes
    now = utc_now()
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, cfg.secret_key, algorithm="HS256")


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    """Decode and verify a signed JWT access token."""
    cfg = settings or get_settings()
    decoded: dict[str, Any] = jwt.decode(token, cfg.secret_key, algorithms=["HS256"])
    return decoded


def _get_fernet(settings: Settings | None = None) -> Fernet:
    cfg = settings or get_settings()
    raw_key = cfg.encryption_key.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))

    if cfg.app_env == "prod":
        raise ValueError("ENCRYPTION_KEY must be set in production")

    digest = hashlib.sha256(cfg.secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str, settings: Settings | None = None) -> bytes:
    """Encrypt a secret string using Fernet."""
    return _get_fernet(settings).encrypt(plaintext.encode("utf-8"))


def decrypt_secret(ciphertext: bytes, settings: Settings | None = None) -> str:
    """Decrypt a Fernet-encrypted secret back to plaintext."""
    return _get_fernet(settings).decrypt(ciphertext).decode("utf-8")
