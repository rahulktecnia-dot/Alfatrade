import numpy as np
import pandas as pd

from app.data.indicators import atr, compute_all_indicators, ema, macd, rsi, supertrend, vwap


def _sample_ohlcv(n: int = 60) -> pd.DataFrame:
    idx = pd.date_range("2026-12-01 09:15", periods=n, freq="15min")
    base = 24000.0 + np.linspace(0, 180, n) + np.sin(np.arange(n) / 3.0) * 15.0
    return pd.DataFrame(
        {
            "date": idx,
            "open": base - 5.0,
            "high": base + 12.0,
            "low": base - 12.0,
            "close": base,
            "volume": np.full(n, 10000, dtype=float),
        }
    )


def test_indicators_match_pandas_reference() -> None:
    df = _sample_ohlcv()

    # EMA reference
    ref_ema20 = df["close"].ewm(span=20, adjust=False).mean()
    pd.testing.assert_series_equal(ema(df["close"], 20), ref_ema20)

    # MACD reference
    ref_macd = df["close"].ewm(span=12, adjust=False).mean() - df["close"].ewm(
        span=26, adjust=False
    ).mean()
    ref_sig = ref_macd.ewm(span=9, adjust=False).mean()
    macd_df = macd(df["close"])
    pd.testing.assert_series_equal(macd_df["macd"], ref_macd, check_names=False)
    pd.testing.assert_series_equal(macd_df["macd_signal"], ref_sig, check_names=False)

    # VWAP reference
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    ref_vwap = (tp * df["volume"]).cumsum() / df["volume"].cumsum()
    pd.testing.assert_series_equal(vwap(df), ref_vwap)

    # RSI bounds
    rsi_vals = rsi(df["close"], 14).dropna()
    assert ((rsi_vals >= 0.0) & (rsi_vals <= 100.0)).all()

    # ATR positive
    atr_vals = atr(df, 14).dropna()
    assert (atr_vals > 0.0).all()

    # Supertrend direction in {1, -1}
    st_df = supertrend(df)
    assert set(st_df["supertrend_dir"].unique()).issubset({1, -1})

    snapshot = compute_all_indicators(df)
    assert "ema_20" in snapshot
    assert "rsi_14" in snapshot
    assert "supertrend_dir" in snapshot
    assert isinstance(snapshot["support"], list)
    assert isinstance(snapshot["resistance"], list)
