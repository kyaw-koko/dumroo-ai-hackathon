"""Tests for AAPL OHLCV ingestion, CSV cache fallback, quality checks, and 3-way splits."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import data  # noqa: E402


def _make_sample_multiindex_ohlcv(rows: int = 650) -> pd.DataFrame:
    dates = pd.bdate_range("2023-06-01", periods=rows, tz="America/New_York")
    base = pd.Series(range(rows), dtype=float) + 150.0
    frame = pd.DataFrame(
        {
            ("Open", "AAPL"): base.values,
            ("High", "AAPL"): (base + 2.0).values,
            ("Low", "AAPL"): (base - 1.5).values,
            ("Close", "AAPL"): (base + 1.0).values,
            ("Volume", "AAPL"): [1_000_000 + i for i in range(rows)],
        },
        index=dates,
    )
    frame.index.name = "Date"
    return frame


def test_csv_cache_creation_and_offline_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache_file = tmp_path / "aapl_daily.csv"
    sample_raw = _make_sample_multiindex_ohlcv(600)

    monkeypatch.setattr(data.yf, "download", lambda *args, **kwargs: sample_raw)
    live_df = data.load_ohlcv(cache_path=cache_file, use_cache_only=False)

    assert cache_file.exists()
    assert list(live_df.columns) == data.OHLCV_COLUMNS
    assert len(live_df) == 600

    # Simulate yfinance network failure -> automatic fallback to local CSV cache
    def _fail_download(*args, **kwargs):
        raise TimeoutError("Simulated yfinance timeout")

    monkeypatch.setattr(data.yf, "download", _fail_download)
    fallback_df = data.load_ohlcv(cache_path=cache_file, use_cache_only=False)
    cache_only_df = data.load_ohlcv(cache_path=cache_file, use_cache_only=True)

    pd.testing.assert_frame_equal(live_df, fallback_df)
    pd.testing.assert_frame_equal(live_df, cache_only_df)


def test_cached_aapl_data_quality_and_minimum_history() -> None:
    df = data.load_ohlcv(use_cache_only=True)
    quality = data.validate_data_quality(df)

    assert list(df.columns) == data.OHLCV_COLUMNS
    assert quality["row_count"] >= 500
    assert quality["missing_values_count"] == 0
    assert quality["duplicate_dates_count"] == 0
    assert quality["invalid_ohlc_rows_count"] == 0
    assert quality["is_chronological"] is True


def test_validate_data_quality_catches_invalid_rows() -> None:
    bad_df = pd.DataFrame(
        {
            "date": ["2024-01-03", "2024-01-03", "2024-01-02"],
            "open": [100.0, 100.0, 100.0],
            "high": [99.0, 105.0, 105.0],  # row 0: high < open
            "low": [98.0, 102.0, 95.0],    # row 1: low > open
            "close": [100.0, 100.0, -1.0], # row 2: close <= 0
            "volume": [1000, -5, 1000],    # row 1: volume < 0
        }
    )
    quality = data.validate_data_quality(bad_df)

    assert quality["duplicate_dates_count"] == 1
    assert quality["invalid_ohlc_rows_count"] == 3
    assert quality["is_chronological"] is False


def test_chronological_splits_have_zero_overlap_and_json_metadata() -> None:
    df = data.load_ohlcv(use_cache_only=True)
    splits, summary = data.split_chronological(df)

    dev = splits["development"]
    val = splits["validation"]
    unseen = splits["unseen_final_test"]

    assert len(dev) + len(val) + len(unseen) == len(df)
    assert dev["date"].max() < val["date"].min()
    assert val["date"].max() < unseen["date"].min()

    # Must be strictly JSON-serializable
    encoded = json.dumps(summary)
    decoded = json.loads(encoded)
    assert decoded["splits"]["development"]["split_label"] == "DEVELOPMENT"
    assert decoded["splits"]["validation"]["split_label"] == "VALIDATION"
    assert decoded["splits"]["unseen_final_test"]["split_label"] == "UNSEEN"
    assert decoded["splits"]["unseen_final_test"]["dataset_type"] == "UNSEEN_FINAL_TEST"
