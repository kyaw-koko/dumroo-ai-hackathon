"""Strictly causal 5-factor calculation engine for AAPL daily OHLCV bars.

Factors 1-4 produce directional/confirmation scores bounded in [-1.0, +1.0].
Factor 5 (Volatility: ATR14 / Close) is kept strictly separate as a risk indicator/gate
and is never mapped into a directional score.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd

from data import load_ohlcv

WARMUP_BARS = 50
DIRECTIONAL_SCORE_COLUMNS = [
    "trend_score",
    "momentum_score",
    "volume_score",
    "breakout_score",
]
INDICATOR_AND_FACTOR_COLUMNS = [
    "sma_20",
    "sma_50",
    "ema_20",
    "ema_50",
    "rsi_14",
    "trend_raw",
    "trend_score",
    "momentum_raw",
    "momentum_score",
    "volume_raw",
    "volume_score",
    "breakout_raw",
    "close_loc",
    "breakout_score",
    "atr_14",
    "volatility_pct",
]


def _wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    total = avg_gain + avg_loss
    rsi = pd.Series(np.nan, index=close.index, dtype=float)
    valid = total.notna()
    nonzero = valid & (total > 0.0)
    rsi.loc[valid & ~nonzero] = 50.0  # Flat window -> neutral RSI instead of 0/0 NaN.
    rsi.loc[nonzero] = 100.0 * avg_gain.loc[nonzero] / total.loc[nonzero]
    return rsi


def _wilder_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    prev_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return true_range.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


def compute_factors(df: pd.DataFrame) -> pd.DataFrame:
    """Compute causal indicators, 4 directional scores in [-1, 1], and separate volatility."""
    if df.empty:
        raise ValueError("Cannot compute factors on an empty dataframe.")

    out = df.copy()
    close = out["close"].astype(float)
    high = out["high"].astype(float)
    low = out["low"].astype(float)
    volume = out["volume"].astype(float)

    # Chart overlays (strictly backward-looking)
    out["sma_20"] = close.rolling(20, min_periods=20).mean()
    out["sma_50"] = close.rolling(50, min_periods=50).mean()
    out["is_warmed_up"] = np.arange(len(out)) >= WARMUP_BARS

    # 1. Trend (EMA20 vs EMA50)
    ema_20 = close.ewm(span=20, adjust=False).mean()
    ema_50 = close.ewm(span=50, adjust=False).mean()
    out["ema_20"] = ema_20
    out["ema_50"] = ema_50
    out["trend_raw"] = ((ema_20 - ema_50) / ema_50).where(ema_50 != 0.0, 0.0)
    out["trend_score"] = (out["trend_raw"] / 0.05).clip(-1.0, 1.0)

    # 2. Momentum (RSI14)
    rsi_14 = _wilder_rsi(close, period=14)
    out["rsi_14"] = rsi_14
    out["momentum_raw"] = rsi_14
    out["momentum_score"] = ((rsi_14 - 50.0) / 25.0).clip(-1.0, 1.0)

    # 3. Volume (Direction-aware volume confirmation)
    avg_vol_20 = volume.rolling(20, min_periods=20).mean()
    vol_ratio = pd.Series(np.nan, index=out.index, dtype=float)
    valid_vol = avg_vol_20.notna()
    nonzero_vol = valid_vol & (avg_vol_20 > 0.0)
    vol_ratio.loc[valid_vol & ~nonzero_vol] = 0.0
    vol_ratio.loc[nonzero_vol] = volume.loc[nonzero_vol] / avg_vol_20.loc[nonzero_vol]

    price_dir = np.sign(close - close.shift(1)).fillna(0.0)
    vol_strength = ((vol_ratio - 0.8) / 1.2).clip(0.0, 1.0)
    out["volume_raw"] = vol_ratio
    out["volume_score"] = (price_dir * vol_strength).clip(-1.0, 1.0)

    # 4. Bonus: Breakout Conviction (causal prior 20-day channel + intraday close location)
    prior_high_20 = high.rolling(20, min_periods=20).max().shift(1)
    prior_low_20 = low.rolling(20, min_periods=20).min().shift(1)
    channel_range = prior_high_20 - prior_low_20

    channel_pos = pd.Series(np.nan, index=out.index, dtype=float)
    valid_chan = prior_high_20.notna() & prior_low_20.notna()
    nonzero_chan = valid_chan & (channel_range > 0.0)
    channel_pos.loc[valid_chan & ~nonzero_chan] = 0.0
    channel_pos.loc[nonzero_chan] = (
        2.0 * (close.loc[nonzero_chan] - prior_low_20.loc[nonzero_chan]) / channel_range.loc[nonzero_chan] - 1.0
    ).clip(-1.0, 1.0)

    bar_range = high - low
    close_loc = pd.Series(0.0, index=out.index, dtype=float)
    nonzero_bar = bar_range > 0.0
    close_loc.loc[nonzero_bar] = (
        (2.0 * close.loc[nonzero_bar] - high.loc[nonzero_bar] - low.loc[nonzero_bar]) / bar_range.loc[nonzero_bar]
    ).clip(-1.0, 1.0)

    out["breakout_raw"] = channel_pos
    out["close_loc"] = close_loc
    out["breakout_score"] = (0.6 * channel_pos + 0.4 * close_loc).clip(-1.0, 1.0)

    # 5. Volatility Risk Gate (SEPARATE from directional scores)
    atr_14 = _wilder_atr(high, low, close, period=14)
    out["atr_14"] = atr_14
    out["volatility_pct"] = (atr_14 / close).where(close > 0.0, np.nan)

    return out


def _py_float(value: Any) -> float | None:
    if pd.isna(value) or not np.isfinite(value):
        return None
    return float(value)


def get_factor_snapshot(df: pd.DataFrame, date_str: str) -> dict[str, Any]:
    """Return a JSON-serializable factor snapshot for the requested YYYY-MM-DD date."""
    matches = df.loc[df["date"] == date_str]
    if matches.empty:
        raise ValueError(f"Date {date_str!r} not found in dataframe.")
    row = matches.iloc[-1]

    return {
        "date": str(row["date"]),
        "close": _py_float(row["close"]),
        "sma_20": _py_float(row["sma_20"]),
        "sma_50": _py_float(row["sma_50"]),
        "ema_20": _py_float(row["ema_20"]),
        "ema_50": _py_float(row["ema_50"]),
        "is_warmed_up": bool(row["is_warmed_up"]),
        "directional_factors": {
            "trend": {
                "raw": _py_float(row["trend_raw"]),
                "score": _py_float(row["trend_score"]),
            },
            "momentum": {
                "raw": _py_float(row["momentum_raw"]),
                "score": _py_float(row["momentum_score"]),
            },
            "volume": {
                "raw": _py_float(row["volume_raw"]),
                "score": _py_float(row["volume_score"]),
            },
            "breakout_conviction": {
                "raw": _py_float(row["breakout_raw"]),
                "close_loc": _py_float(row["close_loc"]),
                "score": _py_float(row["breakout_score"]),
            },
        },
        "volatility_risk_gate": {
            "atr_14": _py_float(row["atr_14"]),
            "volatility_pct": _py_float(row["volatility_pct"]),
        },
    }


if __name__ == "__main__":
    raw = load_ohlcv(use_cache_only=True)
    factored = compute_factors(raw)
    warmed = factored.loc[factored["is_warmed_up"]]

    summary_cols = DIRECTIONAL_SCORE_COLUMNS + ["volatility_pct"]
    stats = {
        col: {
            "min": round(float(warmed[col].min()), 6),
            "mean": round(float(warmed[col].mean()), 6),
            "median": round(float(warmed[col].median()), 6),
            "max": round(float(warmed[col].max()), 6),
        }
        for col in summary_cols
    }

    latest_date = str(factored["date"].iloc[-1])
    output = {
        "total_rows": int(len(factored)),
        "warmup_rows": int((~factored["is_warmed_up"]).sum()),
        "warmed_up_rows": int(len(warmed)),
        "warmed_up_stats": stats,
        "latest_snapshot": get_factor_snapshot(factored, latest_date),
    }
    print(json.dumps(output, indent=2))
