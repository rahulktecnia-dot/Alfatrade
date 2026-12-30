from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import pandas as pd

from app.data.indicators import ema, rsi


@dataclass(frozen=True)
class BacktestSignal:
    side: Literal["BUY", "SELL"]
    stop_loss: float
    target: float


SignalFn = Callable[[pd.DataFrame], BacktestSignal | None]


def default_ema_rsi_signal(history: pd.DataFrame) -> BacktestSignal | None:
    """Simple deterministic rule-based strategy using only historical bars up to t."""
    if len(history) < 25:
        return None
    closes = history["close"]
    ema20 = ema(closes, 20)
    rsi14 = rsi(closes, 14)

    c_now = float(closes.iloc[-1])
    c_prev = float(closes.iloc[-2])
    e_now = float(ema20.iloc[-1])
    e_prev = float(ema20.iloc[-2])
    r_now = float(rsi14.iloc[-1]) if pd.notna(rsi14.iloc[-1]) else 50.0

    if c_prev <= e_prev and c_now > e_now and r_now < 70.0:
        risk = max(c_now * 0.01, 1.0)
        return BacktestSignal(side="BUY", stop_loss=c_now - risk, target=c_now + 2.0 * risk)
    return None


def run_backtest(
    df: pd.DataFrame,
    signal_fn: SignalFn = default_ema_rsi_signal,
    starting_capital: float = 500_000.0,
    risk_pct: float = 1.0,
) -> dict[str, Any]:
    """
    Look-ahead-safe bar-by-bar backtester.
    `signal_fn` only ever receives `df.iloc[: i + 1]` (strictly no future bars).
    """
    if df.empty or len(df) < 2:
        return {"total_trades": 0, "net_pnl": 0.0, "win_rate": 0.0, "max_drawdown_inr": 0.0, "trades": []}

    equity = starting_capital
    peak = starting_capital
    max_dd = 0.0
    trades: list[dict[str, Any]] = []
    open_trade: dict[str, Any] | None = None

    for i in range(len(df)):
        bar = df.iloc[i]
        high = float(bar["high"])
        low = float(bar["low"])
        close = float(bar["close"])

        if open_trade is not None:
            sl = open_trade["stop_loss"]
            tgt = open_trade["target"]
            entry = open_trade["entry"]
            qty = open_trade["qty"]
            exit_px: float | None = None
            reason = ""

            if open_trade["side"] == "BUY":
                if low <= sl:
                    exit_px, reason = sl, "SL_HIT"
                elif high >= tgt:
                    exit_px, reason = tgt, "TARGET_HIT"
            else:
                if high >= sl:
                    exit_px, reason = sl, "SL_HIT"
                elif low <= tgt:
                    exit_px, reason = tgt, "TARGET_HIT"

            if exit_px is not None:
                direction = 1.0 if open_trade["side"] == "BUY" else -1.0
                pnl = (exit_px - entry) * qty * direction
                risk_amt = abs(entry - sl) * qty
                r_mult = pnl / risk_amt if risk_amt > 0 else 0.0
                equity += pnl
                peak = max(peak, equity)
                max_dd = max(max_dd, peak - equity)
                trades.append(
                    {
                        "entry": round(entry, 2),
                        "exit": round(exit_px, 2),
                        "side": open_trade["side"],
                        "qty": qty,
                        "pnl": round(pnl, 2),
                        "r_multiple": round(r_mult, 2),
                        "exit_reason": reason,
                    }
                )
                open_trade = None
            continue

        # Strictly slice up to current bar i (no future leak)
        history_slice = df.iloc[: i + 1].copy()
        sig = signal_fn(history_slice)
        if sig is not None and i < len(df) - 1:
            risk_per_unit = abs(close - sig.stop_loss)
            if risk_per_unit > 0:
                qty = max(1, int((equity * (risk_pct / 100.0)) / risk_per_unit))
                open_trade = {
                    "side": sig.side,
                    "entry": close,
                    "stop_loss": sig.stop_loss,
                    "target": sig.target,
                    "qty": qty,
                }

    wins = sum(1 for t in trades if t["pnl"] > 0)
    net_pnl = sum(t["pnl"] for t in trades)
    return {
        "total_trades": len(trades),
        "wins": wins,
        "win_rate": round(wins / len(trades) * 100.0, 2) if trades else 0.0,
        "net_pnl": round(net_pnl, 2),
        "max_drawdown_inr": round(max_dd, 2),
        "ending_equity": round(equity, 2),
        "trades": trades,
    }
