"""Tests for causal 5-factor calculation, bounds, warm-up integrity, and look-ahead isolation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import data  # noqa: E402
import factors  # noqa: E402


def _load_factored_aapl() -> pd.DataFrame:
    raw = data.load_ohlcv(use_cache_only=True)
    return factors.compute_factors(raw)


def test_warmed_up_rows_and_splits_have_zero_nans_or_infs() -> None:
    factored = _load_factored_aapl()
    warmed = factored.loc[factored["is_warmed_up"]]

    assert (~factored["is_warmed_up"]).sum() == factors.WARMUP_BARS
    assert len(warmed) > 0

    values = warmed[factors.INDICATOR_AND_FACTOR_COLUMNS].to_numpy(dtype=float)
    assert np.isfinite(values).all()

    splits, _ = data.split_chronological(factored)
    assert splits["validation"]["is_warmed_up"].all()
    assert splits["unseen_final_test"]["is_warmed_up"].all()


def test_directional_scores_bounded_and_volatility_separate() -> None:
    factored = _load_factored_aapl()
    warmed = factored.loc[factored["is_warmed_up"]]

    for col in factors.DIRECTIONAL_SCORE_COLUMNS:
        assert (warmed[col] >= -1.0).all()
        assert (warmed[col] <= 1.0).all()

    assert (warmed["volatility_pct"] > 0.0).all()
    assert "volatility_score" not in factored.columns

    snapshot = factors.get_factor_snapshot(factored, str(factored["date"].iloc[-1]))
    assert set(snapshot["directional_factors"].keys()) == {
        "trend",
        "momentum",
        "volume",
        "breakout_conviction",
    }
    assert set(snapshot["volatility_risk_gate"].keys()) == {"atr_14", "volatility_pct"}
    json.dumps(snapshot)


def test_strict_no_lookahead_bias() -> None:
    raw = data.load_ohlcv(use_cache_only=True)
    baseline = factors.compute_factors(raw)

    cutoff = 300
    mutated = raw.copy()
    mutated.loc[mutated.index > cutoff, ["open", "high", "low", "close"]] *= 5.0
    mutated.loc[mutated.index > cutoff, "volume"] = 999_999_999

    perturbed = factors.compute_factors(mutated)

    for col in factors.INDICATOR_AND_FACTOR_COLUMNS:
        np.testing.assert_allclose(
            baseline.loc[:cutoff, col].to_numpy(dtype=float),
            perturbed.loc[:cutoff, col].to_numpy(dtype=float),
            rtol=0.0,
            atol=1e-12,
            equal_nan=True,
        )


def test_edge_cases_flat_candles_and_flat_prices() -> None:
    rows = 80
    flat_df = pd.DataFrame(
        {
            "date": pd.bdate_range("2025-01-02", periods=rows).strftime("%Y-%m-%d"),
            "open": [100.0] * rows,
            "high": [100.0] * rows,
            "low": [100.0] * rows,
            "close": [100.0] * rows,
            "volume": [1_000_000] * rows,
        }
    )

    out = factors.compute_factors(flat_df)
    warmed = out.loc[out["is_warmed_up"]]

    assert np.isfinite(warmed[factors.INDICATOR_AND_FACTOR_COLUMNS].to_numpy(dtype=float)).all()
    assert (warmed["trend_score"] == 0.0).all()
    assert (warmed["momentum_raw"] == 50.0).all()
    assert (warmed["momentum_score"] == 0.0).all()
    assert (warmed["volume_score"] == 0.0).all()
    assert (warmed["close_loc"] == 0.0).all()
    assert (warmed["breakout_score"] == 0.0).all()
    assert (warmed["volatility_pct"] == 0.0).all()
