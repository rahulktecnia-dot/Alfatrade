from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.data.instruments import InstrumentStore
from app.data.ticker import Tick, TickStore, next_backoff_seconds


def test_instrument_store_lookup_and_expiries() -> None:
    store = InstrumentStore()
    count = store.load_records(
        [
            {
                "instrument_token": 256265,
                "exchange": "NSE",
                "tradingsymbol": "NIFTY 50",
                "segment": "INDICES",
                "instrument_type": "EQ",
                "lot_size": 1,
            },
            {
                "instrument_token": 990001,
                "exchange": "NFO",
                "tradingsymbol": "NIFTY26DEC24500CE",
                "name": "NIFTY",
                "segment": "NFO-OPT",
                "instrument_type": "CE",
                "lot_size": 75,
                "expiry": "2026-12-10",
                "strike": 24500,
            },
        ]
    )
    assert count == 2
    assert store.lot_size("NFO", "NIFTY26DEC24500CE") == 75
    assert store.expiries_for("NIFTY") == [date(2026, 12, 10)]
    assert len(store.option_contracts("NIFTY", date(2026, 12, 10))) == 1


def test_tick_store_freshness_and_backoff() -> None:
    store = TickStore(max_age_sec=3)
    now = utc_now()
    store.update_tick(
        Tick(
            instrument_token=256265,
            symbol="NSE:NIFTY 50",
            last_price=24510.5,
            received_at=now,
        )
    )
    assert store.is_feed_fresh([256265], now=now + timedelta(seconds=2)) is True
    assert store.is_feed_fresh([256265], now=now + timedelta(seconds=5)) is False
    assert next_backoff_seconds(0) == 1.0
    assert next_backoff_seconds(3) == 8.0


def test_ws_live_streams_initial_ticks(client: TestClient) -> None:
    from app.data.ticker import tick_store

    tick_store.update_tick(
        Tick(
            instrument_token=256265,
            symbol="NSE:NIFTY 50",
            last_price=24520.0,
            change_pct=0.45,
        )
    )
    with client.websocket_connect("/ws/live") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "tick"
        assert msg["data"]["symbol"] == "NSE:NIFTY 50"
        assert msg["data"]["last_price"] == 24520.0
