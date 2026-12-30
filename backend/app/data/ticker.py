import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from app.core.clock import utc_now

logger = logging.getLogger(__name__)

# Standard Zerodha NSE index tokens
DEFAULT_INDEX_TOKENS: dict[int, str] = {
    256265: "NSE:NIFTY 50",
    260105: "NSE:NIFTY BANK",
    264969: "NSE:INDIA VIX",
}


@dataclass
class Tick:
    instrument_token: int
    symbol: str
    last_price: float
    change_pct: float = 0.0
    volume: int = 0
    oi: int = 0
    received_at: datetime | None = None

    def to_payload(self) -> dict[str, Any]:
        data = asdict(self)
        data["received_at"] = (self.received_at or utc_now()).isoformat()
        return data


TickListener = Callable[[Tick], Awaitable[None]]


class TickStore:
    """Thread/async-safe store for latest market ticks with stale-feed detection."""

    def __init__(self, max_age_sec: int = 3) -> None:
        self.max_age_sec = max_age_sec
        self._ticks: dict[int, Tick] = {}
        self._listeners: set[TickListener] = set()
        self.connected: bool = False
        self.reconnect_attempts: int = 0

    def subscribe_listener(self, listener: TickListener) -> None:
        self._listeners.add(listener)

    def unsubscribe_listener(self, listener: TickListener) -> None:
        self._listeners.discard(listener)

    def update_tick(self, tick: Tick) -> None:
        if tick.received_at is None:
            tick.received_at = utc_now()
        self._ticks[tick.instrument_token] = tick

    async def publish_tick(self, tick: Tick) -> None:
        self.update_tick(tick)
        for listener in list(self._listeners):
            try:
                await listener(tick)
            except Exception as exc:
                logger.warning("Tick listener failed: %s", exc)

    def get_tick(self, instrument_token: int) -> Tick | None:
        return self._ticks.get(instrument_token)

    def all_ticks(self) -> list[Tick]:
        return list(self._ticks.values())

    def quote_age_seconds(self, instrument_token: int, now: datetime | None = None) -> float | None:
        tick = self._ticks.get(instrument_token)
        if tick is None or tick.received_at is None:
            return None
        ref = now or utc_now()
        return max(0.0, (ref - tick.received_at).total_seconds())

    def is_feed_fresh(
        self,
        instrument_tokens: list[int] | None = None,
        max_age_sec: int | None = None,
        now: datetime | None = None,
    ) -> bool:
        limit = max_age_sec if max_age_sec is not None else self.max_age_sec
        tokens = instrument_tokens or list(self._ticks.keys())
        if not tokens:
            return False
        for token in tokens:
            age = self.quote_age_seconds(token, now=now)
            if age is None or age > limit:
                return False
        return True


def next_backoff_seconds(attempt: int, base: float = 1.0, cap: float = 60.0) -> float:
    """Compute exponential backoff delay for KiteTicker reconnects."""
    return float(min(cap, base * (2 ** max(0, attempt))))


async def stale_feed_watchdog(
    store: TickStore,
    watched_tokens: list[int],
    on_stale: Callable[[list[int]], Awaitable[None]],
    interval_sec: float = 2.0,
) -> None:
    """Periodic watchdog that invokes on_stale if any watched token goes stale."""
    while True:
        await asyncio.sleep(interval_sec)
        stale_tokens = [
            tok
            for tok in watched_tokens
            if (age := store.quote_age_seconds(tok)) is None or age > store.max_age_sec
        ]
        if stale_tokens and store.connected:
            await on_stale(stale_tokens)


tick_store = TickStore(max_age_sec=3)
