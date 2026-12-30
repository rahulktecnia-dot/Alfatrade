import uuid
from decimal import Decimal
from typing import Any

from app.broker.base import BrokerOrder, BrokerPosition, Margins, OrderSpec


def estimate_indian_charges(
    turnover: Decimal,
    side: str,
    segment: str = "EQ",
) -> Decimal:
    """
    Model approximate Indian trading charges (brokerage + STT + exchange + SEBI + stamp + GST).
    [VERIFY exact schedule against Zerodha brokerage calculator before live trading]
    """
    brokerage = min(Decimal("20.00"), (turnover * Decimal("0.0003")).quantize(Decimal("0.01")))
    stt = (turnover * Decimal("0.00025")).quantize(Decimal("0.01")) if side == "SELL" else Decimal("0.00")
    if segment == "OPT" and side == "SELL":
        stt = (turnover * Decimal("0.001")).quantize(Decimal("0.01"))
    exch = (turnover * Decimal("0.0000325")).quantize(Decimal("0.01"))
    sebi = (turnover * Decimal("0.000001")).quantize(Decimal("0.01"))
    stamp = (turnover * Decimal("0.00003")).quantize(Decimal("0.01")) if side == "BUY" else Decimal("0.00")
    gst = ((brokerage + exch + sebi) * Decimal("0.18")).quantize(Decimal("0.01"))
    return (brokerage + stt + exch + sebi + stamp + gst).quantize(Decimal("0.01"))


class PaperBroker:
    """In-memory simulated broker implementing the Broker protocol."""

    def __init__(
        self,
        initial_capital: Decimal = Decimal("500000.00"),
        slippage_pct: Decimal = Decimal("0.0005"),
    ) -> None:
        self.initial_capital = initial_capital
        self.available_cash = initial_capital
        self.slippage_pct = slippage_pct
        self._orders: dict[str, BrokerOrder] = {}
        self._positions: dict[str, BrokerPosition] = {}
        self._ltps: dict[str, float] = {}

    def set_ltp(self, key: str, price: float) -> None:
        self._ltps[key] = price

    async def place_order(self, spec: OrderSpec) -> BrokerOrder:
        oid = f"PAPER-{uuid.uuid4().hex[:10].upper()}"
        sym_key = f"{spec.exchange}:{spec.tradingsymbol}"
        base_px = spec.price or Decimal(str(self._ltps.get(sym_key, 100.0)))

        # SL/SL-M orders sit as TRIGGER PENDING until triggered
        if spec.order_type in ("SL", "SL-M"):
            order = BrokerOrder(
                order_id=oid,
                tradingsymbol=spec.tradingsymbol,
                exchange=spec.exchange,
                side=spec.side,
                qty=spec.qty,
                filled_qty=0,
                avg_price=Decimal("0"),
                status="TRIGGER PENDING",
                order_type=spec.order_type,
                product=spec.product,
                tag=spec.tag,
            )
            self._orders[oid] = order
            return order

        slip = base_px * self.slippage_pct
        fill_px = (base_px + slip if spec.side == "BUY" else base_px - slip).quantize(
            Decimal("0.05")
        )
        order = BrokerOrder(
            order_id=oid,
            tradingsymbol=spec.tradingsymbol,
            exchange=spec.exchange,
            side=spec.side,
            qty=spec.qty,
            filled_qty=spec.qty,
            avg_price=fill_px,
            status="COMPLETE",
            order_type=spec.order_type,
            product=spec.product,
            tag=spec.tag,
        )
        self._orders[oid] = order

        signed_qty = spec.qty if spec.side == "BUY" else -spec.qty
        existing = self._positions.get(sym_key)
        if existing is None:
            self._positions[sym_key] = BrokerPosition(
                exchange=spec.exchange,
                tradingsymbol=spec.tradingsymbol,
                product=spec.product,
                quantity=signed_qty,
                avg_price=fill_px,
                last_price=fill_px,
                pnl=Decimal("0.00"),
            )
        else:
            existing.quantity += signed_qty
            existing.last_price = fill_px
            if existing.quantity == 0:
                del self._positions[sym_key]

        return order

    async def modify_order(self, order_id: str, **changes: Any) -> BrokerOrder:
        order = self._orders[order_id]
        if "qty" in changes:
            order.qty = int(changes["qty"])
        if "price" in changes and changes["price"] is not None:
            order.avg_price = Decimal(str(changes["price"]))
        return order

    async def cancel_order(self, order_id: str) -> None:
        if order_id in self._orders and self._orders[order_id].status in (
            "OPEN",
            "TRIGGER PENDING",
            "PENDING",
        ):
            self._orders[order_id].status = "CANCELLED"

    async def orders(self) -> list[BrokerOrder]:
        return list(self._orders.values())

    async def positions(self) -> list[BrokerPosition]:
        return list(self._positions.values())

    async def margins(self) -> Margins:
        used = sum(
            (abs(p.quantity) * p.avg_price for p in self._positions.values()),
            Decimal("0.00"),
        )
        return Margins(available_cash=self.available_cash - used, used_margin=used)

    async def ltp(self, symbols: list[str]) -> dict[str, float]:
        return {s: self._ltps.get(s, 0.0) for s in symbols}


paper_broker = PaperBroker()
