from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
UTC_TZ = UTC

MARKET_OPEN_TIME = time(9, 15)
MARKET_CLOSE_TIME = time(15, 30)


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC_TZ)


def to_ist(dt: datetime) -> datetime:
    """Convert any datetime (naive treated as UTC) to IST."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC_TZ)
    return dt.astimezone(IST)


def ist_now() -> datetime:
    """Return the current timezone-aware IST datetime."""
    return datetime.now(IST)


def is_market_open(now: datetime | None = None) -> bool:
    """Return True if NSE equity/F&O regular session is open (Mon-Fri 09:15-15:30 IST)."""
    current_ist = to_ist(now) if now else ist_now()
    if current_ist.weekday() >= 5:
        return False
    current_t = current_ist.time()
    return MARKET_OPEN_TIME <= current_t <= MARKET_CLOSE_TIME
