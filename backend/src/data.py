"""AAPL daily OHLCV ingestion, quality validation, CSV cache fallback, and 3-way split.

Price convention: data is fetched with yfinance ``auto_adjust=True``, so Open, High, Low,
and Close are consistently dividend- and split-adjusted across all downstream steps.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import yfinance as yf

OHLCV_COLUMNS = ["date", "open", "high", "low", "close", "volume"]
DEFAULT_TICKER = "AAPL"
DEFAULT_PERIOD = "3y"  # >= 2.5 years (~750 trading days)
DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[2] / "data" / "aapl_daily.csv"
PRICE_CONVENTION = "auto_adjust=True (dividend and split adjusted OHLCV)"


def _normalize_ohlcv(raw_df: pd.DataFrame, ticker: str = DEFAULT_TICKER) -> pd.DataFrame:
    """Flatten yfinance MultiIndex columns, normalize dates to YYYY-MM-DD, and sort ascending."""
    if raw_df is None or raw_df.empty:
        raise ValueError("Empty OHLCV dataframe received.")

    df = raw_df.copy()

    if isinstance(df.columns, pd.MultiIndex):
        if ticker in df.columns.get_level_values(-1):
            df = df.xs(ticker, axis=1, level=-1)
        elif ticker in df.columns.get_level_values(0):
            df = df.xs(ticker, axis=1, level=0)
        else:
            df.columns = df.columns.get_level_values(0)

    if not any(str(c).strip().lower() in ("date", "datetime") for c in df.columns):
        df = df.reset_index()

    df.columns = [str(c).strip().lower() for c in df.columns]
    if "date" not in df.columns:
        if "datetime" in df.columns:
            df = df.rename(columns={"datetime": "date"})
        elif "index" in df.columns:
            df = df.rename(columns={"index": "date"})

    missing_cols = [c for c in OHLCV_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required OHLCV columns: {missing_cols}")

    df = df[OHLCV_COLUMNS].copy()
    # strftime preserves the exchange calendar date whether timestamps are tz-aware or naive.
    df["date"] = pd.to_datetime(df["date"], errors="raise").dt.strftime("%Y-%m-%d")

    for col in ("open", "high", "low", "close"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
    if df["volume"].notna().all():
        df["volume"] = df["volume"].astype("int64")

    df = df.sort_values("date", ascending=True).reset_index(drop=True)
    return df


def load_ohlcv(
    ticker: str = DEFAULT_TICKER,
    period: str = DEFAULT_PERIOD,
    cache_path: Path | str = DEFAULT_CACHE_PATH,
    use_cache_only: bool = False,
    timeout: int = 15,
) -> pd.DataFrame:
    """Fetch AAPL daily OHLCV with auto_adjust=True and fall back to local CSV cache on failure."""
    cache_file = Path(cache_path)

    if not use_cache_only:
        try:
            raw_df = yf.download(
                ticker,
                period=period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                timeout=timeout,
            )
            df = _normalize_ohlcv(raw_df, ticker=ticker)
            df = df.dropna(subset=OHLCV_COLUMNS).drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)
            if df.empty:
                raise ValueError(f"No valid OHLCV rows remained for {ticker} after cleaning.")
            if df["volume"].notna().all():
                df["volume"] = df["volume"].astype("int64")
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(cache_file, index=False)
            return df
        except Exception as exc:
            if not cache_file.exists():
                raise RuntimeError(
                    f"yfinance fetch failed for {ticker} and cache file does not exist at {cache_file}"
                ) from exc

    if not cache_file.exists():
        raise FileNotFoundError(f"Cache file not found at {cache_file}")

    cached_df = pd.read_csv(cache_file)
    return _normalize_ohlcv(cached_df, ticker=ticker)


def validate_data_quality(df: pd.DataFrame) -> dict[str, Any]:
    """Validate OHLCV integrity and return a JSON-serializable quality summary."""
    if df.empty:
        return {
            "row_count": 0,
            "start_date": None,
            "end_date": None,
            "missing_values_count": 0,
            "duplicate_dates_count": 0,
            "invalid_ohlc_rows_count": 0,
            "is_chronological": False,
        }

    missing_values_count = int(df[OHLCV_COLUMNS].isna().sum().sum())
    duplicate_dates_count = int(df["date"].duplicated().sum())

    max_oc = df[["open", "close"]].max(axis=1)
    min_oc = df[["open", "close"]].min(axis=1)
    valid_ohlc = (
        df["open"].notna()
        & df["high"].notna()
        & df["low"].notna()
        & df["close"].notna()
        & df["volume"].notna()
        & (df["high"] >= max_oc)
        & (df["low"] <= min_oc)
        & (df["close"] > 0)
        & (df["volume"] >= 0)
    )
    invalid_ohlc_rows_count = int((~valid_ohlc).sum())

    is_chronological = bool(
        df["date"].notna().all()
        and df["date"].is_monotonic_increasing
        and df["date"].is_unique
    )

    return {
        "row_count": int(len(df)),
        "start_date": str(df["date"].iloc[0]),
        "end_date": str(df["date"].iloc[-1]),
        "missing_values_count": missing_values_count,
        "duplicate_dates_count": duplicate_dates_count,
        "invalid_ohlc_rows_count": invalid_ohlc_rows_count,
        "is_chronological": is_chronological,
    }


def split_chronological(
    df: pd.DataFrame,
    ticker: str = DEFAULT_TICKER,
    dev_ratio: float = 0.60,
    val_ratio: float = 0.20,
) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """Split OHLCV chronologically into development (~60%), validation (~20%), and unseen (~20%)."""
    if not (0 < dev_ratio < 1 and 0 < val_ratio < 1 and dev_ratio + val_ratio < 1):
        raise ValueError("dev_ratio and val_ratio must be positive and sum to less than 1.0.")

    quality = validate_data_quality(df)
    if quality["row_count"] < 3:
        raise ValueError("Need at least 3 rows to form 3 chronological splits.")
    if not quality["is_chronological"]:
        raise ValueError("Dataframe must have strictly increasing unique dates before splitting.")

    n = quality["row_count"]
    dev_end = int(n * dev_ratio)
    val_end = int(n * (dev_ratio + val_ratio))
    if not (0 < dev_end < val_end < n):
        raise ValueError(f"Insufficient rows ({n}) for non-empty 3-way split.")

    splits = {
        "development": df.iloc[:dev_end].reset_index(drop=True),
        "validation": df.iloc[dev_end:val_end].reset_index(drop=True),
        "unseen_final_test": df.iloc[val_end:].reset_index(drop=True),
    }

    label_map = {
        "development": ("DEVELOPMENT", None),
        "validation": ("VALIDATION", "VALIDATION"),
        "unseen_final_test": ("UNSEEN", "UNSEEN_FINAL_TEST"),
    }

    split_meta: dict[str, Any] = {}
    for key, split_df in splits.items():
        split_label, dataset_type = label_map[key]
        entry: dict[str, Any] = {
            "split_label": split_label,
            "row_count": int(len(split_df)),
            "start_date": str(split_df["date"].iloc[0]),
            "end_date": str(split_df["date"].iloc[-1]),
            "ratio": round(len(split_df) / n, 4),
        }
        if dataset_type is not None:
            entry["dataset_type"] = dataset_type
        split_meta[key] = entry

    summary = {
        "ticker": ticker,
        "price_convention": PRICE_CONVENTION,
        "total_rows": n,
        "data_quality": quality,
        "splits": split_meta,
    }
    return splits, summary


if __name__ == "__main__":
    data_df = load_ohlcv()
    _, metadata = split_chronological(data_df)
    print(json.dumps(metadata, indent=2))
