import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st
from sqlalchemy.orm import Session

from app.core.clock import IST, utc_now
from app.models.db import Proposal, RuleConfig
from app.models.schemas import Instrument, TradePlan
from app.rules.context import RuleContext
from app.rules.engine import evaluate, update_rule_config
from app.rules.sizer import compute_position_size


def _make_plan(
    side: str = "BUY",
    entry: str = "1000",
    sl: str = "980",
    target: str = "1040",
    symbol: str = "RELIANCE",
    segment: str = "EQ",
    lot_size: int = 1,
) -> TradePlan:
    return TradePlan(
        proposal_id=uuid.uuid4(),
        instrument=Instrument(exchange="NSE", tradingsymbol=symbol, segment=segment, lot_size=lot_size),  # type: ignore[arg-type]
        side=side,  # type: ignore[arg-type]
        product="MIS",
        entry_price=Decimal(entry),
        stop_loss=Decimal(sl),
        targets=[Decimal(target)],
        quantity_lots=1,
        confidence=0.8,
        rationale="test",
        valid_until=utc_now() + timedelta(minutes=20),
        agent_votes={"technical": "BULLISH"},
    )


def _ok_ctx() -> RuleContext:
    return RuleContext(
        capital=Decimal("500000"),
        proposed_qty=10,
        proposed_risk_pct=0.4,
        now_ist=datetime(2026, 12, 8, 10, 0, tzinfo=IST),
    )


def test_rules_engine_pass_and_all_rejections(db_session: Session) -> None:
    plan = _make_plan()
    db_session.add(
        Proposal(
            id=plan.proposal_id,
            instrument="NSE:RELIANCE",
            segment="EQ",
            side="BUY",
            product="MIS",
            order_type="LIMIT",
            entry_price=plan.entry_price,
            stop_loss=plan.stop_loss,
            targets=[1040.0],
            qty=10,
            lots=10,
            max_loss_inr=Decimal("200"),
            risk_pct=Decimal("0.04"),
            risk_reward=Decimal("2.0"),
            confidence=0.8,
            status="PENDING",
            mode="paper",
            valid_until=plan.valid_until,
        )
    )
    db_session.commit()

    res = evaluate(plan, _ok_ctx(), db=db_session)
    assert res.result == "PASS"
    assert len(res.checks) == 29  # R1..R17 + P1..P12

    # Daily loss breach (R2), consecutive losses (P2), stale quote (R14), outside window (P9)
    bad_ctx = _ok_ctx()
    bad_ctx.today_pnl = Decimal("-15000")
    bad_ctx.consecutive_losses = 3
    bad_ctx.quote_age_sec = 10.0
    bad_ctx.now_ist = datetime(2026, 12, 8, 12, 15, tzinfo=IST)
    bad_res = evaluate(plan, bad_ctx, db=db_session)
    assert bad_res.result == "REJECT"
    rejected_rules = {c.rule for c in bad_res.checks if c.status == "REJECT"}
    assert {"R2", "R14", "P2", "P9"}.issubset(rejected_rules)


def test_naked_option_selling_blocked_r12() -> None:
    opt_sell = _make_plan(
        side="SELL",
        entry="150",
        sl="190",
        target="90",
        symbol="NIFTY26DEC24500CE",
        segment="OPT",
        lot_size=75,
    )
    res = evaluate(opt_sell, _ok_ctx())
    assert res.result == "REJECT"
    assert any(c.rule == "R12" and c.status == "REJECT" for c in res.checks)


def test_delayed_rule_loosening_and_immediate_tightening(db_session: Session) -> None:
    # Tightening R1: 1.0 -> 0.5 applies immediately
    tight = update_rule_config(db_session, "R1", 0.5)
    assert tight["applied_immediately"] is True
    assert tight["value"] == 0.5

    # Loosening R1: 0.5 -> 2.0 is delayed by 24h
    loose = update_rule_config(db_session, "R1", 2.0)
    assert loose["applied_immediately"] is False
    assert loose["value"] == 0.5
    assert loose["pending_value"] == 2.0
    assert loose["effective_from"] is not None

    row = db_session.get(RuleConfig, "R1")
    assert row is not None and row.pending_value == {"key": "R1", "value": 2.0}


@given(
    capital=st.decimals(min_value=50_000, max_value=5_000_000, places=2),
    entry=st.decimals(min_value=50, max_value=5000, places=2),
    risk_dist=st.decimals(min_value=5, max_value=200, places=2),
    lot_size=st.integers(min_value=1, max_value=75),
)
def test_position_sizer_never_exceeds_risk_or_alloc_caps(
    capital: Decimal,
    entry: Decimal,
    risk_dist: Decimal,
    lot_size: int,
) -> None:
    sl = entry - risk_dist
    if sl <= 0:
        return
    res = compute_position_size(
        capital=capital,
        entry_price=entry,
        stop_loss=sl,
        lot_size=lot_size,
        max_risk_pct=1.0,
        max_alloc_pct=20.0,
        max_margin_pct=50.0,
    )
    if res.accepted:
        assert res.lots >= 1
        assert res.qty == res.lots * lot_size
        assert res.risk_pct <= Decimal("1.000")
        assert entry * res.qty <= capital * Decimal("0.20")


async def test_rules_100_percent_branches(db_session: Session) -> None:
    from app.broker.base import OrderSpec
    from app.broker.paper_broker import PaperBroker
    from app.rules.engine import apply_pending_rule_changes, is_loosening_change
    from app.rules.killswitch import trigger_kill_switch
    from app.rules.psychology_gate import (
        check_p1_cooldown_after_loss,
        check_p3_revenge_trade,
        check_p4_overtrading,
        check_p5_fomo_detector,
        check_p6_no_averaging_down,
        check_p7_no_widening_stop,
        check_p8_plan_adherence,
        check_p10_premarket_checklist,
        check_p11_post_big_win_caution,
        check_p12_eod_review,
    )
    from app.rules.risk_gate import (
        check_r6_stop_loss_mandatory,
        check_r12_no_naked_option_selling,
        check_r13_expiry_day_cutoff,
        check_r15_price_drift,
    )

    plan = _make_plan()
    opt_plan = _make_plan(symbol="NIFTY26DEC24500CE", segment="OPT", lot_size=75)
    ctx = _ok_ctx()

    # Sizer edge cases
    assert compute_position_size(Decimal("0"), Decimal("100"), Decimal("90"), 1).accepted is False
    assert compute_position_size(Decimal("100000"), Decimal("100"), Decimal("100"), 1).accepted is False
    capped = compute_position_size(
        Decimal("500000"),
        Decimal("100"),
        Decimal("95"),
        lot_size=10,
        max_order_value_inr=5000.0,
        max_lots_cap=2,
    )
    assert capped.accepted and capped.lots <= 2

    # Risk gate remaining branches
    assert check_r6_stop_loss_mandatory(plan, ctx, False).status == "PASS"
    assert check_r12_no_naked_option_selling(opt_plan, ctx, False).status == "PASS"
    ctx_exp = _ok_ctx()
    ctx_exp.is_expiry_day = True
    ctx_exp.now_ist = datetime(2026, 12, 8, 14, 0, tzinfo=IST)
    assert check_r13_expiry_day_cutoff(opt_plan, ctx_exp, "13:30").status == "REJECT"
    ctx_drift = _ok_ctx()
    ctx_drift.live_price = Decimal("1010")
    assert check_r15_price_drift(plan, ctx_drift, 0.3).status == "REJECT"

    # Psychology gate remaining branches
    ctx_cool = _ok_ctx()
    ctx_cool.minutes_since_last_loss = 10.0
    assert check_p1_cooldown_after_loss(plan, ctx_cool, 30).status == "REJECT"
    assert check_p3_revenge_trade(plan, ctx, False).status == "PASS"
    assert check_p4_overtrading(plan, ctx, False).status == "PASS"
    assert check_p5_fomo_detector(plan, ctx, False).status == "PASS"
    assert check_p6_no_averaging_down(plan, ctx, False).status == "PASS"
    assert check_p7_no_widening_stop(plan, ctx, False).status == "PASS"
    assert check_p8_plan_adherence(plan, ctx, False).status == "PASS"
    assert check_p10_premarket_checklist(plan, ctx, False).status == "PASS"
    ctx_win = _ok_ctx()
    ctx_win.had_big_win_today = True
    assert check_p11_post_big_win_caution(plan, ctx_win, {"size_factor": 0.5}).status == "WARN"
    assert check_p12_eod_review(plan, ctx, True).status == "PASS"

    # Engine: system_status != OK, is_loosening_change branches, pending promotion
    ctx_locked = _ok_ctx()
    ctx_locked.system_status = "LOCKED"
    assert evaluate(plan, ctx_locked).result == "REJECT"

    assert is_loosening_change("R7", 1.5, 1.0) is True
    assert is_loosening_change("R6", True, False) is True
    assert is_loosening_change("UNKNOWN", 1, 2) is False

    # Schedule loosening & force effective_from into past to test promotion
    update_rule_config(db_session, "R1", 0.8)
    update_rule_config(db_session, "R1", 1.5)
    row = db_session.get(RuleConfig, "R1")
    assert row is not None
    row.effective_from = utc_now() - timedelta(minutes=1)
    db_session.commit()
    apply_pending_rule_changes(db_session)
    db_session.refresh(row)
    assert row.value == {"key": "R1", "value": 1.5}
    assert row.pending_value is None

    # Also cover row without effective_from
    row.pending_value = {"key": "R1", "value": 1.6}
    row.effective_from = None
    db_session.commit()
    apply_pending_rule_changes(db_session)

    # Kill switch flatten_positions=True
    broker = PaperBroker()
    await broker.place_order(
        OrderSpec(
            exchange="NSE",
            tradingsymbol="RELIANCE",
            side="BUY",
            qty=5,
            order_type="MARKET",
            product="MIS",
            price=Decimal("2500"),
        )
    )
    ks_res = await trigger_kill_switch(db_session, broker=broker, flatten_positions=True)
    assert "RELIANCE" in ks_res["squared_off"]
