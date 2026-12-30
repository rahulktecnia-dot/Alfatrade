from dataclasses import dataclass

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class AutoModeCheckResult:
    allowed: bool
    reason: str = ""


def check_auto_mode_gate(
    lots: int,
    auto_orders_today: int,
    trial_days_completed: int,
    zero_violations_in_trial: bool,
    settings: Settings | None = None,
) -> AutoModeCheckResult:
    """
    Phase 6 gated Auto Mode guard (BUILD_SPEC Section 11):
    - Requires AUTO_MODE_ENABLED=true (only after written Zerodha confirmation)
    - Enforces minimal-quantity caps during 14-day trial (max 1 lot, max 2 auto orders/day)
    - Blocks scaling above 1 lot until 14-day zero-violation trial is completed
    """
    cfg = settings or get_settings()
    if not cfg.auto_mode_enabled:
        return AutoModeCheckResult(
            allowed=False,
            reason="AUTO_MODE_ENABLED=false (written Zerodha confirmation required)",
        )
    if auto_orders_today >= 2:
        return AutoModeCheckResult(
            allowed=False,
            reason="Auto mode daily order cap (2) reached",
        )
    if (trial_days_completed < 14 or not zero_violations_in_trial) and lots > 1:
        return AutoModeCheckResult(
            allowed=False,
            reason="Trial period (<14 days or violations > 0) restricts Auto mode to max 1 lot",
        )
    return AutoModeCheckResult(allowed=True, reason="Auto mode gate passed")
