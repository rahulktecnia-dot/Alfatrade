import time
from collections import defaultdict, deque

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)
_login_attempts: dict[str, deque[float]] = defaultdict(deque)


def check_ip_allowlist(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Enforce optional IP allow-list when ALLOWED_IPS is configured."""
    if not settings.allowed_ips.strip():
        return
    allowed = {ip.strip() for ip in settings.allowed_ips.split(",") if ip.strip()}
    client_ip = request.client.host if request.client else ""
    if client_ip not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="IP not allowed",
        )


def enforce_login_rate_limit(
    request: Request,
    max_attempts: int = 5,
    window_seconds: int = 60,
) -> None:
    """Simple sliding-window rate limit for login attempts per client IP."""
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _login_attempts[client_ip]
    while bucket and now - bucket[0] > window_seconds:
        bucket.popleft()
    if len(bucket) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait and try again.",
        )
    bucket.append(now)


def reset_login_rate_limit() -> None:
    """Clear rate limit buckets (used in tests)."""
    _login_attempts.clear()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
    _: None = Depends(check_ip_allowlist),
) -> str:
    """Validate Bearer JWT and return the authenticated subject."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = decode_access_token(credentials.credentials, settings=settings)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    return subject
