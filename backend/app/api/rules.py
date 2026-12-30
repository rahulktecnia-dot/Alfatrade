from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.clock import ist_now
from app.core.db import get_db
from app.models.db import DisciplineDaily, RuleConfig
from app.rules.engine import load_rule_values, update_rule_config

router = APIRouter(prefix="/api", tags=["rules"])


class RuleUpdateRequest(BaseModel):
    value: Any


@router.get("/rules")
def get_rules(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    effective = load_rule_values(db)
    db_rows = {r.rule_id: r for r in db.scalars(select(RuleConfig)).all()}
    out: list[dict[str, Any]] = []
    for rule_id, val in effective.items():
        row = db_rows.get(rule_id)
        out.append(
            {
                "rule_id": rule_id,
                "value": val,
                "pending_value": row.pending_value if row else None,
                "effective_from": row.effective_from.isoformat()
                if row and row.effective_from
                else None,
            }
        )
    return out


@router.put("/rules/{rule_id}")
def put_rule(
    rule_id: str,
    payload: RuleUpdateRequest,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return update_rule_config(db, rule_id=rule_id, new_value=payload.value, actor=current_user)


@router.get("/discipline/today")
def discipline_today(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    today = ist_now().date()
    row = db.get(DisciplineDaily, today)
    return {
        "date": today.isoformat(),
        "score": row.score if row else 100,
        "violations": row.violations if row else 0,
        "details": row.details if row else {},
    }
