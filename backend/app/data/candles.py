import asyncio
import time
from datetime import datetime
from typing import Any, Protocol

import pandas as pd


class HistoricalFetcher(Protocol):
    def historical_data(
        self,
        instrument_token: int,
        from_date: datetime,
        to_date: datetime,
        interval: str,
        oi: bool = False,
    ) -> list[dict[str, Any]]: ...


class TokenBucketRateLimiter:
    """Async token-bucket rate limiter for Kite historical API calls."""

    def __init__(self, rate_per_sec: float = 3.0, capacity: int = 3) -> None:
        self.rate_per_sec = rate_per_sec
        self.capacity = float(capacity)
        self._tokens = float(capacity)
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate_per_sec)
            self._last_refill = now
            if self._tokens < 1.0:
                wait_time = (1.0 - self._tokens) / self.rate_per_sec
                await asyncio.sleep(wait_time)
                self._tokens = 0.0
                self._last_refill = time.monotonic()
            else:
                self._tokens -= 1.0


class CandleService:
    """Fetch and cache historical OHLCV candles with rate limiting."""

    def __init__(self, rate_per_sec: float = 3.0, cache_ttl_sec: int = 30) -> None:
        self._limiter = TokenBucketRateLimiter(rate_per_sec=rate_per_sec)
        self._cache_ttl_sec = cache_ttl_sec
        self._cache: dict[tuple[int, str, str, str], tuple[float, pd.DataFrame]] = {}

    async def get_candles(
        self,
        fetcher: HistoricalFetcher,
        instrument_token: int,
        from_date: datetime,
        to_date: datetime,
        interval: str = "15minute",
        oi: bool = False,
    ) -> pd.DataFrame:
        key = (instrument_token, interval, from_date.isoformat(), to_date.isoformat())
        now = time.monotonic()
        cached = self._cache.get(key)
        if cached is not None and (now - cached[0]) <= self._cache_ttl_sec:
            return cached[1].copy()

        await self._limiter.acquire()
        rows = await asyncio.to_thread(
            fetcher.historical_data,
            instrument_token,
            from_date,
            to_date,
            interval,
            oi,
        )
        df = pd.DataFrame(rows)
        if not df.empty and "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date").reset_index(drop=True)
        self._cache[key] = (now, df)
        return df.copy()

    def clear_cache(self) -> None:
        self._cache.clear()


candle_service = CandleService()
