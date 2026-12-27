"""Tests for causal t->t+1 backtesting, costs, SL/TP tie-break, drawdown halt, and results.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import backtest  # noqa: E402
from decision import StrategyConfig  # noqa: E402


def _make_bar(
    date: str,
    open_: float,
    high: float,
    low: float,
    close: float,
    *,
    trend: float = 0.0,
    momentum: float = 0.0,
    volume: float = 0.0,
    breakout: float = 0.0,
    volatility_pct: float = 0.015,
    is_warmed_up: bool = True,
) -> dict[str, object]:
    return {
        "date": date,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": 1_000_000,
        "is_warmed_up": is_warmed_up,
        "trend_raw": 0.02,
        "trend_score": trend,
        "momentum_raw": 55.0,
        "momentum_score": momentum,
        "volume_raw": 1.0,
        "volume_score": volume,
        "breakout_raw": 0.2,
        "breakout_score": breakout,
        "atr_14": close * volatility_pct,
        "volatility_pct": volatility_pct,
    }


def test_strict_t_to_t1_open_execution_and_transaction_costs() -> None:
    # Day 0 close gives BUY -> MUST execute on Day 1 Open (105.0), never Day 0 Close (100.0).
    # Day 1 close gives SELL -> MUST execute on Day 2 Open (120.0).
    df = pd.DataFrame(
        [
            _make_bar("2026-01-02", 100.0, 101.0, 99.0, 100.0, trend=1.0, momentum=1.0),
            _make_bar("2026-01-05", 105.0, 107.0, 104.0, 106.0, trend=-1.0, momentum=-1.0),
            _make_bar("2026-01-06", 120.0, 121.0, 119.0, 120.0, trend=0.0, momentum=0.0),
        ]
    )
    cfg = StrategyConfig(stop_loss_pct=0.20, take_profit_pct=0.50)
    zero_cost_cfg = StrategyConfig(stop_loss_pct=0.20, take_profit_pct=0.50, commission_pct=0.0, slippage_pct=0.0)

    paid = backtest.run_backtest(df, config=cfg, initial_capital=10000.0, dataset_label="TEST")
    free = backtest.run_backtest(df, config=zero_cost_cfg, initial_capital=10000.0, dataset_label="TEST")

    assert paid["closed_trades_count"] == 1
    trade = paid["trade_ledger"][0]
    assert trade["entry_date"] == "2026-01-05"
    assert trade["exit_date"] == "2026-01-06"
    assert trade["entry_price"] == pytest.approx(105.0 * (1.0 + cfg.slippage_pct), rel=1e-6)
    assert trade["exit_price"] == pytest.approx(120.0 * (1.0 - cfg.slippage_pct), rel=1e-6)
    assert trade["exit_reason"] == "SIGNAL_EXIT"
    assert paid["total_fees_paid"] > 0.0
    assert paid["net_profit"] < free["net_profit"]


def test_conservative_sl_tp_same_candle_tie_breaker() -> None:
    # Day 0 triggers BUY -> Day 1 opens at 100.0 (SL=96.0, TP=108.0),
    # and Day 1 candle hits BOTH low=95.0 and high=110.0 -> MUST choose STOP_LOSS_CONSERVATIVE.
    df = pd.DataFrame(
        [
            _make_bar("2026-01-02", 100.0, 101.0, 99.0, 100.0, trend=1.0, momentum=1.0),
            _make_bar("2026-01-05", 100.0, 110.0, 95.0, 105.0, trend=0.0, momentum=0.0),
        ]
    )
    res = backtest.run_backtest(df, config=StrategyConfig(), initial_capital=10000.0, dataset_label="TEST")

    assert res["closed_trades_count"] == 1
    assert res["trade_ledger"][0]["exit_reason"] == "STOP_LOSS_CONSERVATIVE"
    assert res["trade_ledger"][0]["net_pnl"] < 0.0


def test_zero_closed_trades_returns_na_win_rate() -> None:
    df = pd.DataFrame(
        [
            _make_bar("2026-01-02", 100.0, 101.0, 99.0, 100.0, trend=0.0),
            _make_bar("2026-01-05", 100.0, 101.0, 99.0, 100.0, trend=0.0),
        ]
    )
    res = backtest.run_backtest(df, config=StrategyConfig(), initial_capital=10000.0, dataset_label="TEST")

    assert res["closed_trades_count"] == 0
    assert res["win_rate"] is None
    assert res["win_rate_display"] == "N/A — No closed trades"


def test_max_drawdown_circuit_breaker_blocks_new_entries() -> None:
    # Tight 2% max_drawdown_limit_pct with 5% stop-loss: trade 1 loses >2%, halting Day 2's max-bullish BUY.
    df = pd.DataFrame(
        [
            _make_bar("2026-01-02", 100.0, 101.0, 99.0, 100.0, trend=1.0, momentum=1.0),
            _make_bar("2026-01-05", 100.0, 100.0, 90.0, 91.0, trend=1.0, momentum=1.0),
            _make_bar("2026-01-06", 91.0, 95.0, 91.0, 94.0, trend=1.0, momentum=1.0),
            _make_bar("2026-01-07", 94.0, 96.0, 93.0, 95.0, trend=1.0, momentum=1.0),
        ]
    )
    cfg = StrategyConfig(
        stop_loss_pct=0.05,
        risk_per_trade_pct=0.05,
        max_exposure_pct=0.80,
        max_drawdown_limit_pct=0.02,
    )
    res = backtest.run_backtest(df, config=cfg, initial_capital=10000.0, dataset_label="TEST")

    assert res["closed_trades_count"] == 1
    assert res["has_open_position"] is False
    assert "MAX_DRAWDOWN_VETO" in res["daily_decisions"][1]["reason_codes"]


def test_validation_ablation_and_results_json_integrity() -> None:
    results_path = backtest.DEFAULT_RESULTS_PATH
    assert results_path.exists()

    def _reject_nan_inf(constant: str) -> None:
        raise ValueError(f"Invalid JSON constant encountered: {constant}")

    payload = json.loads(results_path.read_text(encoding="utf-8"), parse_constant=_reject_nan_inf)

    ablation = payload["ablation_validation"]
    assert len(ablation) == 3
    for row in ablation:
        assert abs(sum(row["weights"].values()) - 1.0) <= 1e-6

    assert payload["unseen_final_test"]["dataset_type"] == "UNSEEN_FINAL_TEST"
    assert payload["unseen_final_test"]["is_frozen_unseen"] is True
    assert payload["unseen_final_test"]["config_hash"] == payload["config_hash"]
