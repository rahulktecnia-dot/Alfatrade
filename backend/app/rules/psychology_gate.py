from datetime import time
from typing import Any, Literal

from app.core.clock import ist_now
from app.models.schemas import RuleCheck, TradePlan
from app.rules.context import RuleContext


def _check(rule: str, ok: bool, detail: str, warn_only: bool = False) -> RuleCheck:
    status: Literal["PASS", "REJECT", "WARN"] = (
        "PASS" if ok else "WARN" if warn_only else "REJECT"
    )
    return RuleCheck(rule=rule, status=status, detail=detail)


def check_p1_cooldown_after_loss(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    cooldown_min = float(val)
    if ctx.minutes_since_last_loss is None:
        return _check("P1", True, "no recent loss")
    ok = ctx.minutes_since_last_loss >= cooldown_min
    return _check("P1", ok, f"since loss {ctx.minutes_since_last_loss:.1f}m >= {cooldown_min:.0f}m")


def check_p2_consecutive_losses(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    max_losses = int(val)
    ok = ctx.consecutive_losses < max_losses
    return _check("P2", ok, f"consecutive losses {ctx.consecutive_losses} < {max_losses}")


def check_p3_revenge_trade(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P3", True, "revenge detector disabled")
    same_sym = ctx.last_loss_symbol == plan.instrument.tradingsymbol
    soon = ctx.minutes_since_last_loss is not None and ctx.minutes_since_last_loss < 60
    larger = ctx.proposed_qty > ctx.last_loss_qty and ctx.last_loss_qty > 0
    return _check("P3", not (same_sym and soon and larger), "no revenge sizing after loss")


def check_p4_overtrading(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P4", True, "overtrading detector disabled")
    ok = ctx.trades_today < 4
    return _check("P4", ok, f"trades today {ctx.trades_today} within baseline")


def check_p5_fomo_detector(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P5", True, "FOMO detector disabled")
    ok = ctx.planned_entry_distance_pct <= 1.0
    return _check("P5", ok, f"entry distance {ctx.planned_entry_distance_pct:.2f}% <= 1.0%")


def check_p6_no_averaging_down(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P6", True, "averaging down check disabled")
    return _check("P6", not ctx.is_averaging_down, "no averaging down on losing position")


def check_p7_no_widening_stop(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P7", True, "stop-widening check disabled")
    return _check("P7", not ctx.is_widening_stop, "stop-loss not widened")


def check_p8_plan_adherence(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P8", True, "plan adherence check disabled")
    return _check("P8", ctx.has_exit_edit_reason, "exit rules have logged reason")


def check_p9_trading_windows(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    windows = list(val)
    now_t = (ctx.now_ist or ist_now()).time()
    in_window = False
    for start_s, end_s in windows:
        sh, sm = [int(x) for x in start_s.split(":")]
        eh, em = [int(x) for x in end_s.split(":")]
        if time(sh, sm) <= now_t <= time(eh, em):
            in_window = True
            break
    return _check("P9", in_window, f"time {now_t.strftime('%H:%M')} in allowed windows")


def check_p10_premarket_checklist(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P10", True, "premarket checklist optional")
    return _check("P10", ctx.premarket_checklist_done, "pre-market checklist completed")


def check_p11_post_big_win_caution(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not ctx.had_big_win_today:
        return _check("P11", True, "no post-big-win caution triggered")
    cfg = dict(val)
    factor = float(cfg.get("size_factor", 0.5))
    return _check("P11", False, f"post-big-win size factor {factor}x active", warn_only=True)


def check_p12_eod_review(plan: TradePlan, ctx: RuleContext, val: Any) -> RuleCheck:
    if not bool(val):
        return _check("P12", True, "EOD review gate disabled")
    return _check("P12", ctx.eod_review_done, "previous EOD journal review completed")


PSYCHOLOGY_RULES = [
    ("P1", check_p1_cooldown_after_loss),
    ("P2", check_p2_consecutive_losses),
    ("P3", check_p3_revenge_trade),
    ("P4", check_p4_overtrading),
    ("P5", check_p5_fomo_detector),
    ("P6", check_p6_no_averaging_down),
    ("P7", check_p7_no_widening_stop),
    ("P8", check_p8_plan_adherence),
    ("P9", check_p9_trading_windows),
    ("P10", check_p10_premarket_checklist),
    ("P11", check_p11_post_big_win_caution),
    ("P12", check_p12_eod_review),
]
