import uuid
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.clock import UTC_TZ, utc_now
from app.models.db import RuleConfig, RuleEvaluation
from app.models.schemas import RuleCheck, RuleResult, TradePlan
from app.rules.context import DEFAULT_RULE_VALUES, RuleContext
from app.rules.psychology_gate import PSYCHOLOGY_RULES
from app.rules.risk_gate import RISK_RULES

# Rules where a HIGHER numeric value is LOOSER (e.g., max risk 1% -> 2%)
_HIGHER_IS_LOOSER = {"R1", "R2", "R3", "R4", "R5", "R8", "R9", "R14", "R15", "R17", "P2"}
# Rules where a LOWER numeric value is LOOSER (e.g., min R:R 1.5 -> 1.0, cooldown 30 -> 10)
_LOWER_IS_LOOSER = {"R7", "P1"}


def _extract_value(raw: Any) -> Any:
    if isinstance(raw, dict) and "value" in raw and "key" in raw:
        return raw["value"]
    return raw


def apply_pending_rule_changes(db: Session) -> None:
    """Promote any pending_value whose effective_from <= now."""
    now = utc_now()
    rows = db.scalars(select(RuleConfig).where(RuleConfig.pending_value.is_not(None))).all()
    changed = False
    for row in rows:
        if row.effective_from is None or row.pending_value is None:
            continue
        eff = row.effective_from if row.effective_from.tzinfo else row.effective_from.replace(tzinfo=UTC_TZ)
        if eff <= now:
            row.value = row.pending_value
            row.pending_value = None
            row.effective_from = None
            changed = True
    if changed:
        db.commit()


def load_rule_values(db: Session | None) -> dict[str, Any]:
    """Load effective rule thresholds from DB (with defaults fallback)."""
    values = dict(DEFAULT_RULE_VALUES)
    if db is None:
        return values
    apply_pending_rule_changes(db)
    for row in db.scalars(select(RuleConfig)).all():
        values[row.rule_id] = _extract_value(row.value)
    return values


def is_loosening_change(rule_id: str, old_val: Any, new_val: Any) -> bool:
    """Return True if changing old_val -> new_val weakens risk/psychology discipline."""
    if rule_id in _HIGHER_IS_LOOSER:
        return float(new_val) > float(old_val)
    if rule_id in _LOWER_IS_LOOSER:
        return float(new_val) < float(old_val)
    if isinstance(old_val, bool) and isinstance(new_val, bool):
        return old_val is True and new_val is False
    return False


def update_rule_config(
    db: Session,
    rule_id: str,
    new_value: Any,
    actor: str = "owner",
    delay_hours: int = 24,
) -> dict[str, Any]:
    """
    Update a rule threshold:
    - Tightening applies immediately.
    - Loosening sets pending_value + effective_from = now + 24h.
    """
    row = db.get(RuleConfig, rule_id)
    if row is None:
        old_val = DEFAULT_RULE_VALUES.get(rule_id)
        row = RuleConfig(rule_id=rule_id, value={"key": rule_id, "value": old_val})
        db.add(row)
        db.flush()

    old_val = _extract_value(row.value)
    loosening = old_val is not None and is_loosening_change(rule_id, old_val, new_value)
    wrapped_new = {"key": rule_id, "value": new_value}

    if loosening:
        effective_from = utc_now() + timedelta(hours=delay_hours)
        row.pending_value = wrapped_new
        row.effective_from = effective_from
        write_audit(
            db,
            actor=actor,
            action="rules.loosening_scheduled",
            details={
                "rule_id": rule_id,
                "old_value": old_val,
                "pending_value": new_value,
                "effective_from": effective_from.isoformat(),
            },
        )
        db.commit()
        return {
            "rule_id": rule_id,
            "applied_immediately": False,
            "value": old_val,
            "pending_value": new_value,
            "effective_from": effective_from.isoformat(),
        }

    row.value = wrapped_new
    row.pending_value = None
    row.effective_from = None
    write_audit(
        db,
        actor=actor,
        action="rules.updated",
        details={"rule_id": rule_id, "old_value": old_val, "new_value": new_value},
    )
    db.commit()
    return {
        "rule_id": rule_id,
        "applied_immediately": True,
        "value": new_value,
        "pending_value": None,
        "effective_from": None,
    }


def evaluate(
    plan: TradePlan,
    ctx: RuleContext,
    db: Session | None = None,
) -> RuleResult:
    """Evaluate all deterministic Risk & Psychology rules and persist RuleEvaluation."""
    cfg = load_rule_values(db)
    checks: list[RuleCheck] = []

    if ctx.system_status != "OK":
        checks.append(
            RuleCheck(
                rule="SYS_STATE",
                status="REJECT",
                detail=f"system_status={ctx.system_status}",
            )
        )

    for rule_id, fn in RISK_RULES + PSYCHOLOGY_RULES:
        checks.append(fn(plan, ctx, cfg[rule_id]))

    result_status: Literal["PASS", "REJECT"] = (
        "PASS" if all(c.status != "REJECT" for c in checks) else "REJECT"
    )
    result = RuleResult(proposal_id=plan.proposal_id, result=result_status, checks=checks)

    if db is not None:
        db.add(
            RuleEvaluation(
                id=uuid.uuid4(),
                proposal_id=plan.proposal_id,
                result=result.result,
                checks=[c.model_dump() for c in checks],
            )
        )
        db.commit()

    return result
