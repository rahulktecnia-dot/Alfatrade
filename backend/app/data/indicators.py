from typing import Any

import numpy as np
import pandas as pd


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential moving average (standard span=period, adjust=False)."""
    return series.ewm(span=period, adjust=False).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's Relative Strength Index (RSI)."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    result = 100.0 - (100.0 / (1.0 + rs))
    return result.fillna(100.0).where(avg_loss == 0.0, result)


def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """MACD line, signal line, and histogram."""
    macd_line = ema(series, fast) - ema(series, slow)
    signal_line = ema(macd_line, signal)
    hist = macd_line - signal_line
    return pd.DataFrame(
        {"macd": macd_line, "macd_signal": signal_line, "macd_hist": hist},
        index=series.index,
    )


def vwap(df: pd.DataFrame) -> pd.Series:
    """Cumulative Volume Weighted Average Price."""
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    cum_vol = df["volume"].cumsum().replace(0.0, np.nan)
    return (typical_price * df["volume"]).cumsum() / cum_vol


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range (Wilder smoothing)."""
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


def supertrend(
    df: pd.DataFrame,
    period: int = 10,
    multiplier: float = 3.0,
) -> pd.DataFrame:
    """Supertrend indicator returning `supertrend` and `supertrend_dir` (1=bullish, -1=bearish)."""
    hl2 = (df["high"] + df["low"]) / 2.0
    atr_val = atr(df, period=period)
    upper_basic = hl2 + multiplier * atr_val
    lower_basic = hl2 - multiplier * atr_val

    upper = upper_basic.copy()
    lower = lower_basic.copy()
    direction = pd.Series(1, index=df.index, dtype="int64")
    st = pd.Series(np.nan, index=df.index, dtype="float64")

    for i in range(1, len(df)):
        if pd.isna(atr_val.iloc[i]):
            continue
        prev_upper = upper.iloc[i - 1]
        prev_lower = lower.iloc[i - 1]
        prev_close = df["close"].iloc[i - 1]

        if pd.notna(prev_upper):
            upper.iloc[i] = (
                upper_basic.iloc[i]
                if (upper_basic.iloc[i] < prev_upper or prev_close > prev_upper)
                else prev_upper
            )
        if pd.notna(prev_lower):
            lower.iloc[i] = (
                lower_basic.iloc[i]
                if (lower_basic.iloc[i] > prev_lower or prev_close < prev_lower)
                else prev_lower
            )

        prev_st = st.iloc[i - 1]
        close_i = df["close"].iloc[i]
        if pd.isna(prev_st):
            direction.iloc[i] = 1 if close_i >= hl2.iloc[i] else -1
        elif prev_st == prev_upper:
            direction.iloc[i] = 1 if close_i > upper.iloc[i] else -1
        else:
            direction.iloc[i] = -1 if close_i < lower.iloc[i] else 1

        st.iloc[i] = lower.iloc[i] if direction.iloc[i] == 1 else upper.iloc[i]

    return pd.DataFrame({"supertrend": st, "supertrend_dir": direction}, index=df.index)


def support_resistance(df: pd.DataFrame, window: int = 5) -> dict[str, list[float]]:
    """Detect swing high (resistance) and swing low (support) levels."""
    if len(df) < window * 2 + 1:
        return {
            "support": [round(float(df["low"].min()), 2)] if not df.empty else [],
            "resistance": [round(float(df["high"].max()), 2)] if not df.empty else [],
        }

    supports: list[float] = []
    resistances: list[float] = []
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()

    for i in range(window, len(df) - window):
        if lows[i] == np.min(lows[i - window : i + window + 1]):
            supports.append(round(float(lows[i]), 2))
        if highs[i] == np.max(highs[i - window : i + window + 1]):
            resistances.append(round(float(highs[i]), 2))

    return {
        "support": sorted(set(supports))[-5:],
        "resistance": sorted(set(resistances))[:5],
    }


def compute_all_indicators(df: pd.DataFrame) -> dict[str, Any]:
    """Compute full technical indicator snapshot for the latest bar."""
    if df.empty:
        return {}
    work = df.copy()
    work["ema_20"] = ema(work["close"], 20)
    work["ema_50"] = ema(work["close"], 50)
    work["rsi_14"] = rsi(work["close"], 14)
    macd_df = macd(work["close"])
    work["vwap"] = vwap(work)
    work["atr_14"] = atr(work, 14)
    st_df = supertrend(work)

    last = work.iloc[-1]
    last_macd = macd_df.iloc[-1]
    last_st = st_df.iloc[-1]
    sr = support_resistance(work)

    return {
        "close": round(float(last["close"]), 2),
        "ema_20": round(float(last["ema_20"]), 2),
        "ema_50": round(float(last["ema_50"]), 2),
        "rsi_14": round(float(last["rsi_14"]), 2) if pd.notna(last["rsi_14"]) else None,
        "macd": round(float(last_macd["macd"]), 4),
        "macd_signal": round(float(last_macd["macd_signal"]), 4),
        "macd_hist": round(float(last_macd["macd_hist"]), 4),
        "vwap": round(float(last["vwap"]), 2) if pd.notna(last["vwap"]) else None,
        "atr_14": round(float(last["atr_14"]), 2) if pd.notna(last["atr_14"]) else None,
        "supertrend": round(float(last_st["supertrend"]), 2) if pd.notna(last_st["supertrend"]) else None,
        "supertrend_dir": int(last_st["supertrend_dir"]),
        "support": sr["support"],
        "resistance": sr["resistance"],
    }
