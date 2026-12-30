from datetime import datetime
from decimal import Decimal

import pyotp
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.broker.base import OrderSpec
from app.broker.kite_client import KiteBroker
from app.broker.reconciler import reconcile_positions
from app.core.clock import IST
from app.core.config import Settings
from app.orchestrator.scheduler import should_allow_new_entries, should_trigger_mis_squareoff
from app.orchestrator.state import get_system_state


class MockKiteSDK:
    def __init__(self) -> None:
        self.placed_calls = 0
        self.existing_orders: list[dict] = []
        self.net_positions: list[dict] = []

    def place_order(self, **kwargs) -> str:
        self.placed_calls += 1
        oid = f"KITE-{self.placed_calls}"
        self.existing_orders.append(
            {
                "order_id": oid,
                "tradingsymbol": kwargs["tradingsymbol"],
                "exchange": kwargs["exchange"],
                "transaction_type": kwargs["transaction_type"],
                "quantity": kwargs["quantity"],
                "filled_quantity": 0,
                "average_price": 0,
                "status": "OPEN",
                "order_type": kwargs["order_type"],
                "product": kwargs["product"],
                "tag": kwargs.get("tag"),
            }
        )
        return oid

    def modify_order(self, **kwargs) -> None:
        return None

    def cancel_order(self, **kwargs) -> None:
        return None

    def orders(self) -> list[dict]:
        return list(self.existing_orders)

    def positions(self) -> dict:
        return {"net": list(self.net_positions)}

    def margins(self) -> dict:
        return {"equity": {"available": {"live_balance": 200000}, "utilised": {"debits": 10000}}}

    def ltp(self, symbols: list[str]) -> dict:
        return {s: {"last_price": 2500.0} for s in symbols}


async def test_kite_broker_no_blind_duplicate_order() -> None:
    sdk = MockKiteSDK()
    broker = KiteBroker(sdk)
    spec = OrderSpec(
        exchange="NSE",
        tradingsymbol="RELIANCE",
        side="BUY",
        qty=1,
        order_type="LIMIT",
        product="MIS",
        price=Decimal("2500.00"),
        tag="AD123456",
    )
    o1 = await broker.place_order(spec)
    o2 = await broker.place_order(spec)
    assert o1.order_id == o2.order_id
    assert sdk.placed_calls == 1


async def test_reconciler_locks_system_on_mismatch(db_session: Session) -> None:
    sdk = MockKiteSDK()
    sdk.net_positions = [
        {
            "exchange": "NSE",
            "tradingsymbol": "RELIANCE",
            "product": "MIS",
            "quantity": 5,
            "average_price": 2500,
            "last_price": 2505,
            "pnl": 25,
        }
    ]
    broker = KiteBroker(sdk)
    res = await reconcile_positions(db_session, broker, expected_quantities={"NSE:RELIANCE": 0})
    assert res["matched"] is False
    assert get_system_state(db_session).status == "LOCKED"


def test_mode_switch_blocks_auto_when_disabled(
    client: TestClient,
    test_settings: Settings,
) -> None:
    code = pyotp.TOTP(test_settings.totp_secret).now()
    token = client.post(
        "/api/auth/login",
        json={"password": "CorrectHorseBatteryStaple!", "totp_code": code},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/api/system/mode",
        headers=headers,
        json={"mode": "auto", "confirm_phrase": "ENABLE AUTO", "totp_code": code},
    )
    assert resp.status_code == 403

    ok_resp = client.post(
        "/api/system/mode",
        headers=headers,
        json={"mode": "approval"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["mode"] == "approval"


def test_scheduler_cutoff_and_squareoff_times() -> None:
    before_cutoff = datetime(2026, 12, 8, 14, 45, tzinfo=IST)
    after_cutoff = datetime(2026, 12, 8, 15, 5, tzinfo=IST)
    at_squareoff = datetime(2026, 12, 8, 15, 16, tzinfo=IST)

    assert should_allow_new_entries(before_cutoff) is True
    assert should_allow_new_entries(after_cutoff) is False
    assert should_trigger_mis_squareoff(after_cutoff) is False
    assert should_trigger_mis_squareoff(at_squareoff) is True
