from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class OrderSpec:
    exchange: str
    tradingsymbol: str
    side: Literal["BUY", "SELL"]
    qty: int
    order_type: Literal["LIMIT", "MARKET", "SL", "SL-M"]
    product: Literal["MIS", "NRML", "CNC"]
    price: Decimal | None = None
    trigger_price: Decimal | None = None
    tag: str | None = None


@dataclass
class BrokerOrder:
    order_id: str
    tradingsymbol: str
    exchange: str
    side: Literal["BUY", "SELL"]
    qty: int
    filled_qty: int
    avg_price: Decimal
    status: str  # OPEN | COMPLETE | CANCELLED | REJECTED | TRIGGER PENDING
    order_type: str
    product: str
    tag: str | None = None
    rejection_reason: str | None = None


@dataclass
class BrokerPosition:
    exchange: str
    tradingsymbol: str
    product: str
    quantity: int
    avg_price: Decimal
    last_price: Decimal
    pnl: Decimal


@dataclass
class Margins:
    available_cash: Decimal
    used_margin: Decimal


class Broker(Protocol):
    async def place_order(self, spec: OrderSpec) -> BrokerOrder: ...
    async def modify_order(self, order_id: str, **changes: Any) -> BrokerOrder: ...
    async def cancel_order(self, order_id: str) -> None: ...
    async def orders(self) -> list[BrokerOrder]: ...
    async def positions(self) -> list[BrokerPosition]: ...
    async def margins(self) -> Margins: ...
    async def ltp(self, symbols: list[str]) -> dict[str, float]: ...
