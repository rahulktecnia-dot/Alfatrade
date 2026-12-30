from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.broker.paper_broker import paper_broker
from app.core.audit import write_audit
from app.core.clock import is_market_open, ist_now, utc_now
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.security import verify_totp
from app.data.kite_auth import get_active_kite_access_token
from app.data.ticker import tick_store
from app.models.db import Setting
from app.models.schemas import SystemStatusResponse
from app.notify.telegram import send_telegram_message
from app.orchestrator.state import get_system_state, set_system_state

router = APIRouter(prefix="/api/system", tags=["system"])


class KillRequest(BaseModel):
    reason: str = "Manual kill switch triggered"
    flatten_positions: bool = False


class UnlockRequest(BaseModel):
    totp_code: str


class ModeSwitchRequest(BaseModel):
    mode: Literal["paper", "approval", "auto"]
    confirm_phrase: str | None = None
    totp_code: str | None = None


@router.get("/status", response_model=SystemStatusResponse)
def system_status(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SystemStatusResponse:
    """Return current system status, Kite token validity, and feed health."""
    now_utc = utc_now()
    now_ist = ist_now()
    state = get_system_state(db)
    kite_token = get_active_kite_access_token(db, settings=settings)

    return SystemStatusResponse(
        status=state.status,
        lock_reason=state.reason,
        mode=settings.mode,
        auto_mode_enabled=settings.auto_mode_enabled,
        market_open=is_market_open(now_utc),
        kite_connected=kite_token is not None,
        feed_healthy=tick_store.is_feed_fresh() if tick_store.connected else False,
        timestamp_utc=now_utc.isoformat(),
        timestamp_ist=now_ist.isoformat(),
    )


@router.post("/kill")
async def kill_switch(
    payload: KillRequest,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    from app.rules.killswitch import trigger_kill_switch

    res = await trigger_kill_switch(
        db=db,
        broker=paper_broker,
        reason=payload.reason,
        actor=current_user,
        flatten_positions=payload.flatten_positions,
    )
    await send_telegram_message(f"KILL SWITCH TRIGGERED: {payload.reason}", db=db, settings=settings)
    return res


@router.post("/unlock")
def unlock_system(
    payload: UnlockRequest,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    if not verify_totp(payload.totp_code, settings.totp_secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid TOTP code")
    state = set_system_state(db, "OK", reason=None, actor=current_user)
    return {"status": state.status}


@router.post("/mode")
def switch_mode(
    payload: ModeSwitchRequest,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Switch execution mode (paper/approval/auto) with strict Auto-mode gate."""
    if payload.mode == "auto":
        if not settings.auto_mode_enabled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="AUTO_MODE_ENABLED is false; Zerodha written confirmation required",
            )
        if payload.confirm_phrase != "ENABLE AUTO":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation phrase 'ENABLE AUTO' required",
            )
        if not payload.totp_code or not verify_totp(payload.totp_code, settings.totp_secret):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Valid TOTP required for Auto mode",
            )

    row = db.get(Setting, "execution_mode")
    if row is None:
        db.add(Setting(key="execution_mode", value={"mode": payload.mode}))
    else:
        row.value = {"mode": payload.mode}

    write_audit(
        db,
        actor=current_user,
        action="system.mode_switched",
        details={"mode": payload.mode},
    )
    db.commit()
    return {"mode": payload.mode}
