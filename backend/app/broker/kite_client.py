from decimal import Decimal
from typing import Any

from kiteconnect import KiteConnect

from app.broker.base import BrokerOrder, BrokerPosition, Margins, OrderSpec


class KiteBroker:
    """
    Live Zerodha Kite Connect broker implementation behind the Broker protocol.
    Never blind-retries order placement: checks existing orders by tag first.
    """

    def __init__(self, kite_client: KiteConnect | Any) -> None:
        self.kite = kite_client

    async def place_order(self, spec: OrderSpec) -> BrokerOrder:
        # Query existing orders first to prevent duplicate placement on retry
        if spec.tag:
            for existing in await self.orders():
                if existing.tag == spec.tag and existing.status not in ("CANCELLED", "REJECTED"):
                    return existing

        params: dict[str, Any] = {
            "variety": "regular",
            "exchange": spec.exchange,
            "tradingsymbol": spec.tradingsymbol,
            "transaction_type": spec.side,
            "quantity": spec.qty,
            "product": spec.product,
            "order_type": spec.order_type,
        }
        if spec.price is not None and spec.order_type in ("LIMIT", "SL"):
            params["price"] = float(spec.price)
        if spec.trigger_price is not None and spec.order_type in ("SL", "SL-M"):
            params["trigger_price"] = float(spec.trigger_price)
        if spec.tag:
            params["tag"] = spec.tag[:20]

        order_id = str(self.kite.place_order(**params))
        return BrokerOrder(
            order_id=order_id,
            tradingsymbol=spec.tradingsymbol,
            exchange=spec.exchange,
            side=spec.side,
            qty=spec.qty,
            filled_qty=0,
            avg_price=Decimal("0.00"),
            status="OPEN",
            order_type=spec.order_type,
            product=spec.product,
            tag=spec.tag,
        )

    async def modify_order(self, order_id: str, **changes: Any) -> BrokerOrder:
        self.kite.modify_order(variety="regular", order_id=order_id, **changes)
        for order in await self.orders():
            if order.order_id == order_id:
                return order
        return BrokerOrder(
            order_id=order_id,
            tradingsymbol="",
            exchange="",
            side="BUY",
            qty=int(changes.get("quantity", 0)),
            filled_qty=0,
            avg_price=Decimal("0"),
            status="OPEN",
            order_type="LIMIT",
            product="MIS",
        )

    async def cancel_order(self, order_id: str) -> None:
        self.kite.cancel_order(variety="regular", order_id=order_id)

    async def orders(self) -> list[BrokerOrder]:
        raw_orders = self.kite.orders() or []
        return [
            BrokerOrder(
                order_id=str(o["order_id"]),
                tradingsymbol=str(o["tradingsymbol"]),
                exchange=str(o["exchange"]),
                side=str(o["transaction_type"]),  # type: ignore[arg-type]
                qty=int(o["quantity"]),
                filled_qty=int(o.get("filled_quantity", 0)),
                avg_price=Decimal(str(o.get("average_price", 0) or 0)),
                status=str(o["status"]),
                order_type=str(o["order_type"]),
                product=str(o["product"]),
                tag=o.get("tag"),
                rejection_reason=o.get("status_message"),
            )
            for o in raw_orders
        ]

    async def positions(self) -> list[BrokerPosition]:
        raw = self.kite.positions() or {}
        net_positions = raw.get("net", []) if isinstance(raw, dict) else raw
        return [
            BrokerPosition(
                exchange=str(p["exchange"]),
                tradingsymbol=str(p["tradingsymbol"]),
                product=str(p["product"]),
                quantity=int(p["quantity"]),
                avg_price=Decimal(str(p.get("average_price", 0) or 0)),
                last_price=Decimal(str(p.get("last_price", 0) or 0)),
                pnl=Decimal(str(p.get("pnl", 0) or 0)),
            )
            for p in net_positions
        ]

    async def margins(self) -> Margins:
        raw = self.kite.margins() or {}
        eq = raw.get("equity", {})
        avail = eq.get("available", {}).get("live_balance", 0)
        used = eq.get("utilised", {}).get("debits", 0)
        return Margins(
            available_cash=Decimal(str(avail or 0)),
            used_margin=Decimal(str(used or 0)),
        )

    async def ltp(self, symbols: list[str]) -> dict[str, float]:
        raw = self.kite.ltp(symbols) or {}
        return {sym: float(info.get("last_price", 0.0)) for sym, info in raw.items()}
