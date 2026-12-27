"""Tests for StrategyConfig validation, deterministic decisions, risk gates, and risk preview."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import decision  # noqa: E402


def _make_row(
    *,
    trend: float = 0.0,
    momentum: float = 0.0,
    volume: float = 0.0,
    breakout: float = 0.0,
    volatility_pct: float = 0.02,
    is_warmed_up: bool = True,
    close: float = 200.0,
) -> dict[str, object]:
    return {
        "date": "2026-01-15",
        "close": close,
        "is_warmed_up": is_warmed_up,
        "trend_raw": 0.02,
        "trend_score": trend,
        "momentum_raw": 60.0,
        "momentum_score": momentum,
        "volume_raw": 1.2,
        "volume_score": volume,
        "breakout_raw": 0.5,
        "breakout_score": breakout,
        "atr_14": close * volatility_pct,
        "volatility_pct": volatility_pct,
    }


def test_strategy_config_rejects_bad_weights_and_hashes_deterministically() -> None:
    cfg1 = decision.StrategyConfig()
    cfg2 = decision.StrategyConfig()
    assert cfg1.config_hash() == cfg2.config_hash()

    modified = decision.StrategyConfig(entry_threshold=0.30)
    assert modified.config_hash() != cfg1.config_hash()

    with pytest.raises(ValueError):
        decision.StrategyConfig(
            weights={"trend": 0.50, "momentum": 0.30, "volume": 0.10, "breakout_conviction": 0.20}
        )

    with pytest.raises(ValueError):
        decision.StrategyConfig(
            weights={"trend": -0.10, "momentum": 0.50, "volume": 0.30, "breakout_conviction": 0.30}
        )

    with pytest.raises(ValueError):
        decision.StrategyConfig(entry_threshold=-0.10, exit_threshold=0.20)


def test_volatility_veto_blocks_even_max_bullish_scores() -> None:
    row = _make_row(trend=1.0, momentum=1.0, volume=1.0, breakout=1.0, volatility_pct=0.04)
    res = decision.evaluate_decision(row, has_position=False)

    assert res["weighted_score"] == 1.0
    assert res["decision"] == "STAY OUT"
    assert res["risk_veto"]["active"] is True
    assert res["reason_codes"] == ["VOLATILITY_RISK_VETO", "ENTRY_BLOCKED_BY_VOLATILITY"]
    assert "volatility risk veto" in res["explanation"].lower()
    assert "probability of profit" not in res["explanation"].lower()


def test_drawdown_veto_blocks_max_bullish_scores() -> None:
    row = _make_row(trend=1.0, momentum=1.0, volume=1.0, breakout=1.0, volatility_pct=0.015)
    res = decision.evaluate_decision(row, has_position=False, current_drawdown_pct=0.10)

    assert res["decision"] == "STAY OUT"
    assert res["risk_veto"]["active"] is True
    assert res["reason_codes"] == ["MAX_DRAWDOWN_VETO"]
    assert "drawdown" in res["explanation"].lower()


def test_all_four_decision_states_and_warmup_guard() -> None:
    # Warm-up incomplete or NaN -> STAY OUT
    warmup_row = _make_row(trend=1.0, momentum=1.0, volume=1.0, breakout=1.0, is_warmed_up=False)
    res_warmup = decision.evaluate_decision(warmup_row, has_position=False)
    assert res_warmup["decision"] == "STAY OUT"
    assert res_warmup["reason_codes"] == ["INSUFFICIENT_WARMUP"]

    nan_warmup_row = _make_row(trend=1.0, momentum=1.0, volume=1.0, breakout=1.0, is_warmed_up=float("nan"))
    res_nan_warmup = decision.evaluate_decision(nan_warmup_row, has_position=False)
    assert res_nan_warmup["decision"] == "STAY OUT"
    assert res_nan_warmup["reason_codes"] == ["INSUFFICIENT_WARMUP"]

    # BUY when flat, warmed up, score >= 0.25, no veto
    buy_row = _make_row(trend=0.8, momentum=0.4, volume=0.2, breakout=0.4, volatility_pct=0.02)
    res_buy = decision.evaluate_decision(buy_row, has_position=False)
    assert res_buy["decision"] == "BUY"
    assert res_buy["position_status"] == "FLAT"
    assert res_buy["reason_codes"] == ["ENTRY_SIGNAL_CONFIRMED"]
    assert "probability of profit" not in res_buy["explanation"].lower()

    # HOLD when long and score > -0.10
    hold_row = _make_row(trend=0.0, momentum=0.0, volume=0.0, breakout=0.0)
    res_hold = decision.evaluate_decision(hold_row, has_position=True)
    assert res_hold["decision"] == "HOLD"
    assert res_hold["position_status"] == "LONG"
    assert res_hold["reason_codes"] == ["POSITION_HELD"]

    # SELL when long and score <= -0.10
    sell_row = _make_row(trend=-0.5, momentum=-0.4, volume=0.0, breakout=0.0)
    res_sell = decision.evaluate_decision(sell_row, has_position=True)
    assert res_sell["decision"] == "SELL"
    assert res_sell["position_status"] == "LONG"
    assert res_sell["reason_codes"] == ["SIGNAL_BELOW_EXIT_THRESHOLD"]

    # STAY OUT when flat and score < 0.25
    flat_row = _make_row(trend=0.1, momentum=0.1, volume=0.0, breakout=0.1)
    res_stay = decision.evaluate_decision(flat_row, has_position=False)
    assert res_stay["decision"] == "STAY OUT"
    assert res_stay["reason_codes"] == ["SCORE_BELOW_ENTRY_THRESHOLD"]
    json.dumps(res_buy)


def test_risk_preview_enforces_risk_and_exposure_caps() -> None:
    # Default: risk_per_trade=1%, stop_loss=4% -> risk_based_shares = floor(100 / 8) = 12 shares
    # max_exposure=50% -> exposure_capped_shares = floor(5000 / 200) = 25 shares -> binds on risk (12)
    cfg = decision.StrategyConfig()
    preview_risk_bound = decision.compute_risk_preview(price=200.0, equity=10000.0, config=cfg)
    assert preview_risk_bound["risk_based_shares"] == 12
    assert preview_risk_bound["exposure_capped_shares"] == 25
    assert preview_risk_bound["position_size_shares"] == 12
    assert preview_risk_bound["max_risk_dollars"] <= 10000.0 * cfg.risk_per_trade_pct + 1e-9
    assert preview_risk_bound["exposure_pct"] <= cfg.max_exposure_pct + 1e-9

    # Tight exposure cap (10%) -> exposure_capped_shares = floor(1000 / 200) = 5 shares -> binds on exposure (5)
    tight_exp_cfg = decision.StrategyConfig(max_exposure_pct=0.10)
    preview_exp_bound = decision.compute_risk_preview(price=200.0, equity=10000.0, config=tight_exp_cfg)
    assert preview_exp_bound["risk_based_shares"] == 12
    assert preview_exp_bound["exposure_capped_shares"] == 5
    assert preview_exp_bound["position_size_shares"] == 5
    assert preview_exp_bound["exposure_pct"] <= 0.10 + 1e-9

    # Guard equity <= 0
    zero_eq = decision.compute_risk_preview(price=200.0, equity=0.0, config=cfg)
    assert zero_eq["position_size_shares"] == 0
    assert zero_eq["exposure_pct"] == 0.0
