from datetime import time
from decimal import Decimal
from typing import Any

from app.core.clock import ist_now
from app.models.schemas import RuleCheck, TradePlan
from app.rules.context import RuleContext


def _check(rule: str, ok: bool, detail: str) -> RuleCheck:
    return RuleCheck(rule=rule, status="PASS" if ok else "REJECT", detail=detail)


def check_r1_max_risk_per_trade(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit = float(val)
    ok = ctx.proposed_risk_pct <= limit
    return _check("R1", ok, f"risk {ctx.proposed_risk_pct:.2f}% <= {limit:.2f}%")


def check_r2_daily_max_loss(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit_pct = float(val)
    loss_pct = float((-ctx.today_pnl / ctx.capital) * Decimal("100")) if ctx.capital > 0 else 100.0
    ok = loss_pct < limit_pct
    return _check("R2", ok, f"daily loss {max(0.0, loss_pct):.2f}% < {limit_pct:.2f}%")


def check_r3_weekly_max_loss(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit_pct = float(val)
    loss_pct = float((-ctx.week_pnl / ctx.capital) * Decimal("100")) if ctx.capital > 0 else 100.0
    ok = loss_pct < limit_pct
    return _check("R3", ok, f"weekly loss {max(0.0, loss_pct):.2f}% < {limit_pct:.2f}%")


def check_r4_max_open_positions(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit = int(val)
    ok = ctx.open_positions_count < limit
    return _check("R4", ok, f"open positions {ctx.open_positions_count} < {limit}")


def check_r5_max_trades_per_day(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit = int(val)
    ok = ctx.trades_today < limit
    return _check("R5", ok, f"trades today {ctx.trades_today} < {limit}")


def check_r6_stop_loss_mandatory(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("R6", True, "stop-loss check disabled")
    valid = plan.stop_loss > 0 and (
        (plan.side == "BUY" and plan.stop_loss < plan.entry_price)
        or (plan.side == "SELL" and plan.stop_loss > plan.entry_price)
    )
    return _check("R6", valid, f"stop_loss={plan.stop_loss} valid for {plan.side}")


def check_r7_min_risk_reward(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    min_rr = float(val)
    risk = abs(plan.entry_price - plan.stop_loss)
    reward = abs(plan.targets[0] - plan.entry_price) if plan.targets else Decimal("0")
    rr = float(reward / risk) if risk > 0 else 0.0
    return _check("R7", rr >= min_rr, f"R:R {rr:.2f} >= {min_rr:.2f}")


def check_r8_max_alloc_per_instrument(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit_pct = float(val)
    order_val = plan.entry_price * Decimal(ctx.proposed_qty)
    total_alloc = ctx.instrument_allocation_inr + order_val
    alloc_pct = float((total_alloc / ctx.capital) * Decimal("100")) if ctx.capital > 0 else 100.0
    return _check("R8", alloc_pct <= limit_pct, f"instrument alloc {alloc_pct:.2f}% <= {limit_pct:.2f}%")


def check_r9_max_margin_utilisation(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit_pct = float(val)
    order_val = plan.entry_price * Decimal(ctx.proposed_qty)
    margin_pct = (
        float(((ctx.margin_used + order_val) / ctx.capital) * Decimal("100"))
        if ctx.capital > 0
        else 100.0
    )
    return _check("R9", margin_pct <= limit_pct, f"margin {margin_pct:.2f}% <= {limit_pct:.2f}%")


def check_r10_allowed_instruments(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    whitelist = [str(s).upper() for s in val]
    sym = plan.instrument.tradingsymbol.upper()
    ok = any(sym.startswith(item) for item in whitelist)
    return _check("R10", ok, f"{sym} in whitelist")


def check_r11_liquidity_filter(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    cfg = dict(val)
    min_vol = int(cfg.get("min_volume", 10000))
    max_spread = float(cfg.get("max_spread_pct", 0.5))
    min_oi = int(cfg.get("min_oi", 50000))
    ok = ctx.volume >= min_vol and ctx.bid_ask_spread_pct <= max_spread
    if plan.instrument.segment == "OPT":
        ok = ok and ctx.option_oi >= min_oi
    return _check("R11", ok, f"vol={ctx.volume}, spread={ctx.bid_ask_spread_pct}%, oi={ctx.option_oi}")


def check_r12_no_naked_option_selling(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("R12", True, "naked option selling rule disabled")
    is_naked_short = (
        plan.instrument.segment == "OPT"
        and plan.side == "SELL"
        and not ctx.is_defined_risk_spread
    )
    return _check("R12", not is_naked_short, "no naked option selling")


def check_r13_expiry_day_cutoff(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if plan.instrument.segment != "OPT" or not ctx.is_expiry_day:
        return _check("R13", True, "not expiry-day option entry")
    hh, mm = [int(p) for p in str(val).split(":")]
    now_t = (ctx.now_ist or ist_now()).time()
    ok = now_t <= time(hh, mm)
    return _check("R13", ok, f"expiry cutoff {val}, now={now_t.strftime('%H:%M')}")


def check_r14_quote_freshness(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    max_age = float(val)
    ok = ctx.quote_age_sec <= max_age
    return _check("R14", ok, f"quote age {ctx.quote_age_sec:.2f}s <= {max_age:.2f}s")


def check_r15_price_drift(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    max_drift = float(val)
    if ctx.live_price is None or plan.entry_price <= 0:
        return _check("R15", True, "no live_price drift check needed")
    drift_pct = float(abs(ctx.live_price - plan.entry_price) / plan.entry_price * Decimal("100"))
    return _check("R15", drift_pct <= max_drift, f"price drift {drift_pct:.3f}% <= {max_drift:.3f}%")


def check_r16_hard_order_caps(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    cfg = dict(val)
    max_val = float(cfg.get("max_order_value_inr", 200000))
    max_lots = int(cfg.get("max_lots", 2))
    order_val = float(plan.entry_price * Decimal(ctx.proposed_qty))
    lots = max(1, ctx.proposed_qty // max(1, plan.instrument.lot_size))
    lots_ok = lots <= max_lots if plan.instrument.segment in ("FUT", "OPT") else True
    ok = order_val <= max_val and lots_ok
    return _check("R16", ok, f"order_val={order_val:.0f}<={max_val:.0f}, lots={lots}<={max_lots}")


def check_r17_order_rate_guard(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    limit = int(val)
    ok = ctx.orders_last_minute < limit
    return _check("R17", ok, f"orders/min {ctx.orders_last_minute} < {limit}")


RISK_RULES = [
    ("R1", check_r1_max_risk_per_trade),
    ("R2", check_r2_daily_max_loss),
    ("R3", check_r3_weekly_max_loss),
    ("R4", check_r4_max_open_positions),
    ("R5", check_r5_max_trades_per_day),
    ("R6", check_r6_stop_loss_mandatory),
    ("R7", check_r7_min_risk_reward),
    ("R8", check_r8_max_alloc_per_instrument),
    ("R9", check_r9_max_margin_utilisation),
    ("R10", check_r10_allowed_instruments),
    ("R11", check_r11_liquidity_filter),
    ("R12", check_r12_no_naked_option_selling),
    ("R13", check_r13_expiry_day_cutoff),
    ("R14", check_r14_quote_freshness),
    ("R15", check_r15_price_drift),
    ("R16", check_r16_hard_order_caps),
    ("R17", check_r17_order_rate_guard),
]
