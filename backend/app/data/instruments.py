from dataclasses import dataclass
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True)
class InstrumentInfo:
    instrument_token: int
    exchange: str
    tradingsymbol: str
    name: str
    segment: str
    instrument_type: str
    lot_size: int
    tick_size: float
    expiry: date | None = None
    strike: float | None = None

    @property
    def key(self) -> str:
        return f"{self.exchange}:{self.tradingsymbol}"


def _parse_expiry(raw: Any) -> date | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if isinstance(raw, datetime):
        return raw.date()
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


class InstrumentStore:
    """In-memory daily instruments master for fast symbol <-> token & option chain lookups."""

    def __init__(self) -> None:
        self._by_key: dict[str, InstrumentInfo] = {}
        self._by_token: dict[int, InstrumentInfo] = {}
        self.last_loaded_at: datetime | None = None

    def load_records(self, records: list[dict[str, Any]], loaded_at: datetime | None = None) -> int:
        by_key: dict[str, InstrumentInfo] = {}
        by_token: dict[int, InstrumentInfo] = {}
        for rec in records:
            token = int(rec["instrument_token"])
            exchange = str(rec["exchange"]).upper()
            symbol = str(rec["tradingsymbol"]).upper()
            strike_raw = rec.get("strike")
            strike = (
                float(strike_raw)
                if isinstance(strike_raw, int | float | str) and strike_raw not in ("", 0, 0.0)
                else None
            )
            info = InstrumentInfo(
                instrument_token=token,
                exchange=exchange,
                tradingsymbol=symbol,
                name=str(rec.get("name") or symbol).upper(),
                segment=str(rec.get("segment") or exchange).upper(),
                instrument_type=str(rec.get("instrument_type") or "EQ").upper(),
                lot_size=int(rec.get("lot_size") or 1),
                tick_size=float(rec.get("tick_size") or 0.05),
                expiry=_parse_expiry(rec.get("expiry")),
                strike=strike,
            )
            by_key[info.key] = info
            by_token[info.instrument_token] = info

        self._by_key = by_key
        self._by_token = by_token
        self.last_loaded_at = loaded_at
        return len(self._by_token)

    def get_by_symbol(self, exchange: str, tradingsymbol: str) -> InstrumentInfo | None:
        return self._by_key.get(f"{exchange.upper()}:{tradingsymbol.upper()}")

    def get_by_token(self, token: int) -> InstrumentInfo | None:
        return self._by_token.get(token)

    def lot_size(self, exchange: str, tradingsymbol: str) -> int:
        info = self.get_by_symbol(exchange, tradingsymbol)
        return info.lot_size if info else 1

    def expiries_for(self, name: str, exchange: str = "NFO") -> list[date]:
        target_name = name.upper()
        target_ex = exchange.upper()
        expiries = {
            info.expiry
            for info in self._by_token.values()
            if info.exchange == target_ex and info.name == target_name and info.expiry is not None
        }
        return sorted(expiries)

    def option_contracts(
        self,
        name: str,
        expiry: date,
        exchange: str = "NFO",
    ) -> list[InstrumentInfo]:
        target_name = name.upper()
        target_ex = exchange.upper()
        return sorted(
            [
                info
                for info in self._by_token.values()
                if info.exchange == target_ex
                and info.name == target_name
                and info.expiry == expiry
                and info.instrument_type in ("CE", "PE")
            ],
            key=lambda x: (x.strike or 0.0, x.instrument_type),
        )


instrument_store = InstrumentStore()
