from datetime import date

from sqlalchemy.orm import Session

from app.core.clock import ist_now
from app.models.db import DisciplineDaily


def update_daily_discipline_score(
    db: Session,
    violations_delta: int = 0,
    score_penalty: int = 0,
    target_date: date | None = None,
) -> DisciplineDaily:
    """Update or initialize today's (IST) discipline score (0-100)."""
    day = target_date or ist_now().date()
    row = db.get(DisciplineDaily, day)
    if row is None:
        row = DisciplineDaily(
            date=day,
            score=max(0, 100 - score_penalty),
            violations=max(0, violations_delta),
            details={},
        )
        db.add(row)
    else:
        row.violations = max(0, row.violations + violations_delta)
        row.score = max(0, min(100, row.score - score_penalty))
    db.commit()
    db.refresh(row)
    return row
