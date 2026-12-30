from datetime import datetime, time

from app.core.clock import ist_now

SCHEDULE_IST = {
    "readiness_check": time(8, 45),
    "feed_subscribe": time(9, 15),
    "new_entry_cutoff": time(15, 0),
    "mis_squareoff": time(15, 15),
    "eod_reconcile": time(15, 35),
}


def should_allow_new_entries(now: datetime | None = None) -> bool:
    """Return False at or after 15:00 IST (or weekends)."""
    current = (now or ist_now())
    if current.weekday() >= 5:
        return False
    return current.time() < SCHEDULE_IST["new_entry_cutoff"]


def should_trigger_mis_squareoff(now: datetime | None = None) -> bool:
    """Return True at or after 15:15 IST on trading days."""
    current = (now or ist_now())
    if current.weekday() >= 5:
        return False
    return current.time() >= SCHEDULE_IST["mis_squareoff"]
