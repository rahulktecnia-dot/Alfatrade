from app.core.config import Settings
from app.rules.auto_gate import check_auto_mode_gate


def test_auto_mode_gate_blocks_when_flag_disabled() -> None:
    cfg = Settings(auto_mode_enabled=False)
    res = check_auto_mode_gate(
        lots=1,
        auto_orders_today=0,
        trial_days_completed=20,
        zero_violations_in_trial=True,
        settings=cfg,
    )
    assert res.allowed is False


def test_auto_mode_gate_enforces_trial_and_daily_caps() -> None:
    cfg = Settings(auto_mode_enabled=True)

    # During 14-day trial, > 1 lot is blocked
    trial_block = check_auto_mode_gate(
        lots=2,
        auto_orders_today=0,
        trial_days_completed=7,
        zero_violations_in_trial=True,
        settings=cfg,
    )
    assert trial_block.allowed is False

    # 1 lot allowed during trial if daily orders < 2
    trial_ok = check_auto_mode_gate(
        lots=1,
        auto_orders_today=1,
        trial_days_completed=7,
        zero_violations_in_trial=True,
        settings=cfg,
    )
    assert trial_ok.allowed is True

    # Daily cap >= 2 blocked
    cap_block = check_auto_mode_gate(
        lots=1,
        auto_orders_today=2,
        trial_days_completed=20,
        zero_violations_in_trial=True,
        settings=cfg,
    )
    assert cap_block.allowed is False
