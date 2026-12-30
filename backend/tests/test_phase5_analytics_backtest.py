import uuid
from decimal import Decimal

import numpy as np
import pandas as pd

from app.backtest.engine import BacktestSignal, run_backtest
from app.journal.analytics import compute_performance
from app.models.db import Trade


def test_compute_performance_matches_hand_calculation() -> None:
    pid = uuid.uuid4()
    trades = [
        Trade(id=uuid.uuid4(), proposal_id=pid, pnl=Decimal("2000.00"), r_multiple=2.0),
        Trade(id=uuid.uuid4(), proposal_id=pid, pnl=Decimal("-1000.00"), r_multiple=-1.0),
        Trade(id=uuid.uuid4(), proposal_id=pid, pnl=Decimal("1500.00"), r_multiple=1.5),
    ]
    perf = compute_performance(trades, starting_capital=100_000.0)
    assert perf["total_trades"] == 3
    assert perf["wins"] == 2
    assert perf["losses"] == 1
    assert perf["net_pnl"] == 2500.0
    assert perf["profit_factor"] == 3.5
    assert perf["max_drawdown_inr"] == 1000.0
    assert len(perf["equity_curve"]) == 4


def test_backtest_has_no_lookahead_leak() -> None:
    """Future-leak canary: modifying bars after index k must not affect signals up to k."""
    n = 50
    idx = pd.date_range("2026-12-01 09:15", periods=n, freq="15min")
    prices = 1000.0 + np.arange(n, dtype=float) * 2.0
    df1 = pd.DataFrame(
        {
            "date": idx,
            "open": prices - 1,
            "high": prices + 3,
            "low": prices - 3,
            "close": prices,
            "volume": np.full(n, 10000),
        }
    )
    df2 = df1.copy()
    # Mutate future bars (index >= 30) dramatically
    df2.loc[30:, "close"] = 5000.0
    df2.loc[30:, "high"] = 5010.0

    observed_lengths_1: list[int] = []
    observed_max_1: list[float] = []

    def canary_signal(hist: pd.DataFrame) -> BacktestSignal | None:
        observed_lengths_1.append(len(hist))
        observed_max_1.append(float(hist["close"].max()))
        return None

    observed_max_2: list[float] = []

    def canary_signal_2(hist: pd.DataFrame) -> BacktestSignal | None:
        observed_max_2.append(float(hist["close"].max()))
        return None

    run_backtest(df1, signal_fn=canary_signal)
    run_backtest(df2, signal_fn=canary_signal_2)

    # Up to bar 29, both runs saw identical slices (no future leak)
    assert observed_lengths_1[:30] == list(range(1, 31))
    assert observed_max_1[:30] == observed_max_2[:30]
