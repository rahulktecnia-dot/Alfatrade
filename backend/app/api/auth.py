from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import check_ip_allowlist, enforce_login_rate_limit, get_current_user
from app.core.audit import write_audit
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.security import create_access_token, verify_password, verify_totp
from app.data.kite_auth import (
    TokenException,
    exchange_kite_request_token,
    get_kite_login_url,
    handle_kite_token_exception,
)
from app.models.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: None = Depends(check_ip_allowlist),
) -> TokenResponse:
    """Authenticate the single owner using password + TOTP."""
    enforce_login_rate_limit(request)

    if not settings.admin_password_hash or not settings.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication credentials are not configured",
        )

    password_ok = verify_password(payload.password, settings.admin_password_hash)
    totp_ok = verify_totp(payload.totp_code, settings.totp_secret)

    if not (password_ok and totp_ok):
        write_audit(
            db,
            actor="anonymous",
            action="auth.login_failed",
            details={"client_ip": request.client.host if request.client else "unknown"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    token = create_access_token(subject="owner", settings=settings)
    write_audit(
        db,
        actor="owner",
        action="auth.login_success",
        details={"client_ip": request.client.host if request.client else "unknown"},
    )
    db.commit()
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_expire_minutes,
    )


@router.get("/me")
def me(current_user: str = Depends(get_current_user)) -> dict[str, str]:
    """Return the authenticated user identity."""
    return {"user": current_user}


@router.get("/kite/login-url")
def kite_login_url(
    _: str = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Return Zerodha Kite Connect login URL."""
    try:
        return {"login_url": get_kite_login_url(settings=settings)}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get("/kite/callback")
def kite_callback(
    request_token: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Exchange Kite request_token for access_token and persist encrypted session."""
    try:
        session_row = exchange_kite_request_token(
            db=db,
            request_token=request_token,
            settings=settings,
        )
        return {
            "status": "connected",
            "user_id": session_row.user_id or "",
            "expires_at": session_row.expires_at.isoformat(),
        }
    except TokenException as exc:
        handle_kite_token_exception(db, exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Kite session expired or invalid request_token",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
