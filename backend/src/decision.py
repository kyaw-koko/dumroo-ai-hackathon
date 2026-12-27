"""Deterministic 5-factor decision and risk preview engine.

Directional weights sum strictly to 1.0 across Trend, Momentum, Volume, and Breakout
Conviction. Volatility (ATR14 / Close) is evaluated exclusively as a separate Risk Veto
gate and never enters the weighted directional score.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, field_validator, model_validator

from data import load_ohlcv, split_chronological
from factors import compute_factors

FACTOR_SPECS = (
    ("trend", "trend_raw", "trend_score", "Trend"),
    ("momentum", "momentum_raw", "momentum_score", "Momentum"),
    ("volume", "volume_raw", "volume_score", "Volume"),
    ("breakout_conviction", "breakout_raw", "breakout_score", "Breakout Conviction"),
)
WEIGHT_KEYS = tuple(spec[0] for spec in FACTOR_SPECS)


class StrategyConfig(BaseModel):
    """Validated strategy parameters, risk controls, and transaction cost assumptions."""

    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "trend": 0.35,
            "momentum": 0.25,
            "volume": 0.15,
            "breakout_conviction": 0.25,
        }
    )
    entry_threshold: float = 0.25
    exit_threshold: float = -0.10
    volatility_veto_threshold: float = Field(default=0.035, gt=0.0)
    stop_loss_pct: float = Field(default=0.04, gt=0.0, lt=1.0)
    take_profit_pct: float = Field(default=0.08, gt=0.0)
    risk_per_trade_pct: float = Field(default=0.01, gt=0.0, le=1.0)
    max_exposure_pct: float = Field(default=0.50, gt=0.0, le=1.0)
    max_drawdown_limit_pct: float = Field(default=0.10, gt=0.0, le=1.0)
    monthly_profit_target_pct: float = Field(default=0.03, gt=0.0)
    commission_pct: float = Field(default=0.001, ge=0.0)
    slippage_pct: float = Field(default=0.0005, ge=0.0)

    @field_validator("weights")
    @classmethod
    def _validate_weights(cls, value: dict[str, float]) -> dict[str, float]:
        if set(value.keys()) != set(WEIGHT_KEYS):
            raise ValueError(f"weights must contain exact keys {WEIGHT_KEYS}, got {tuple(value.keys())}.")
        for k, w in value.items():
            if not np.isfinite(w) or w < 0.0:
                raise ValueError(f"Weight for {k!r} must be finite and >= 0.0, got {w!r}.")
        total = sum(value.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Directional weights must sum to 1.0 (got {total:.8f}).")
        return {k: float(value[k]) for k in WEIGHT_KEYS}

    @model_validator(mode="after")
    def _validate_thresholds(self) -> StrategyConfig:
        if self.entry_threshold <= self.exit_threshold:
            raise ValueError(
                f"entry_threshold ({self.entry_threshold}) must be greater than "
                f"exit_threshold ({self.exit_threshold})."
            )
        return self

    def config_hash(self) -> str:
        """Return deterministic SHA-256 hex digest of the canonical JSON configuration."""
        canonical = json.dumps(self.model_dump(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _safe_float(value: Any) -> float | None:
    if value is None or pd.isna(value) or not np.isfinite(float(value)):
        return None
    return float(value)


def compute_risk_preview(
    price: float,
    equity: float,
    config: StrategyConfig | None = None,
) -> dict[str, Any]:
    """Compute position sizing and SL/TP levels capped by per-trade risk and max exposure."""
    cfg = config or StrategyConfig()
    if not np.isfinite(price) or not np.isfinite(equity) or price <= 0.0 or equity <= 0.0:
        return {
            "price": float(price) if np.isfinite(price) else 0.0,
            "equity": float(equity) if np.isfinite(equity) else 0.0,
            "stop_loss_price": 0.0,
            "take_profit_price": 0.0,
            "risk_based_shares": 0,
            "exposure_capped_shares": 0,
            "position_size_shares": 0,
            "position_value": 0.0,
            "max_risk_dollars": 0.0,
            "exposure_pct": 0.0,
            "stop_loss_pct": cfg.stop_loss_pct,
            "take_profit_pct": cfg.take_profit_pct,
            "risk_per_trade_pct": cfg.risk_per_trade_pct,
            "max_exposure_pct": cfg.max_exposure_pct,
            "max_drawdown_limit_pct": cfg.max_drawdown_limit_pct,
            "monthly_profit_target_pct": cfg.monthly_profit_target_pct,
        }

    stop_loss_price = price * (1.0 - cfg.stop_loss_pct)
    take_profit_price = price * (1.0 + cfg.take_profit_pct)
    risk_based_shares = math.floor((equity * cfg.risk_per_trade_pct) / (price * cfg.stop_loss_pct))
    exposure_capped_shares = math.floor((equity * cfg.max_exposure_pct) / price)
    position_size_shares = max(0, min(risk_based_shares, exposure_capped_shares))
    position_value = float(position_size_shares * price)
    max_risk_dollars = float(position_size_shares * price * cfg.stop_loss_pct)
    exposure_pct = float(position_value / equity)

    return {
        "price": round(float(price), 4),
        "equity": round(float(equity), 2),
        "stop_loss_price": round(float(stop_loss_price), 4),
        "take_profit_price": round(float(take_profit_price), 4),
        "risk_based_shares": int(risk_based_shares),
        "exposure_capped_shares": int(exposure_capped_shares),
        "position_size_shares": int(position_size_shares),
        "position_value": round(position_value, 2),
        "max_risk_dollars": round(max_risk_dollars, 2),
        "exposure_pct": round(exposure_pct, 6),
        "stop_loss_pct": cfg.stop_loss_pct,
        "take_profit_pct": cfg.take_profit_pct,
        "risk_per_trade_pct": cfg.risk_per_trade_pct,
        "max_exposure_pct": cfg.max_exposure_pct,
        "max_drawdown_limit_pct": cfg.max_drawdown_limit_pct,
        "monthly_profit_target_pct": cfg.monthly_profit_target_pct,
    }


def evaluate_decision(
    row: Mapping[str, Any] | pd.Series,
    has_position: bool = False,
    equity: float = 10000.0,
    current_drawdown_pct: float = 0.0,
    config: StrategyConfig | None = None,
) -> dict[str, Any]:
    """Evaluate a single factored bar deterministically into BUY, SELL, HOLD, or STAY OUT."""
    cfg = config or StrategyConfig()
    date_str = str(row["date"])
    close_price = float(row["close"])
    raw_warm = row["is_warmed_up"] if "is_warmed_up" in row else False
    is_warmed_up = bool(pd.notna(raw_warm) and bool(raw_warm))

    directional_breakdown: dict[str, dict[str, float | None]] = {}
    weighted_sum = 0.0
    scores_complete = True
    top_label = "Trend"
    top_contrib = 0.0
    best_abs_contrib = -1.0

    for key, raw_col, score_col, label in FACTOR_SPECS:
        weight = cfg.weights[key]
        raw_val = _safe_float(row[raw_col] if raw_col in row else None)
        score_val = _safe_float(row[score_col] if score_col in row else None)
        if score_val is None:
            scores_complete = False
            contrib = None
        else:
            contrib = float(weight * score_val)
            weighted_sum += contrib
            if abs(contrib) > best_abs_contrib:
                best_abs_contrib = abs(contrib)
                top_label = label
                top_contrib = contrib

        directional_breakdown[key] = {
            "raw": raw_val,
            "score": score_val,
            "weight": weight,
            "contribution": round(contrib, 6) if contrib is not None else None,
        }

    weighted_score = round(float(np.clip(weighted_sum, -1.0, 1.0)), 6) if scores_complete else 0.0
    atr_14 = _safe_float(row["atr_14"] if "atr_14" in row else None)
    volatility_pct = _safe_float(row["volatility_pct"] if "volatility_pct" in row else None)

    volatility_veto = bool(volatility_pct is not None and volatility_pct >= cfg.volatility_veto_threshold)
    drawdown_veto = bool(current_drawdown_pct >= cfg.max_drawdown_limit_pct)

    veto_reasons: list[str] = []
    if drawdown_veto:
        veto_reasons.append("MAX_DRAWDOWN_VETO")
    if volatility_veto:
        veto_reasons.append("VOLATILITY_RISK_VETO")

    if not is_warmed_up or not scores_complete:
        decision = "STAY OUT"
        reason_codes = ["INSUFFICIENT_WARMUP"]
        explanation = (
            "STAY OUT: Indicator warm-up is incomplete, so directional signals are suppressed."
        )
    elif has_position:
        if weighted_score <= cfg.exit_threshold:
            decision = "SELL"
            reason_codes = ["SIGNAL_BELOW_EXIT_THRESHOLD"]
            explanation = (
                f"SELL: Weighted score {weighted_score:+.3f} is at or below exit threshold "
                f"({cfg.exit_threshold:+.2f}), led by {top_label} ({top_contrib:+.3f})."
            )
        else:
            decision = "HOLD"
            reason_codes = ["POSITION_HELD"]
            explanation = (
                f"HOLD: Weighted score {weighted_score:+.3f} remains above exit threshold "
                f"({cfg.exit_threshold:+.2f}), led by {top_label} ({top_contrib:+.3f})."
            )
    else:
        if drawdown_veto:
            decision = "STAY OUT"
            reason_codes = ["MAX_DRAWDOWN_VETO"]
            explanation = (
                f"STAY OUT: Drawdown limit breached ({current_drawdown_pct:.2%} >= "
                f"{cfg.max_drawdown_limit_pct:.2%}), halting new entries despite weighted score "
                f"{weighted_score:+.3f} (entry threshold {cfg.entry_threshold:+.2f})."
            )
        elif volatility_veto:
            decision = "STAY OUT"
            reason_codes = ["VOLATILITY_RISK_VETO"]
            vol_str = f"{volatility_pct:.2%}" if volatility_pct is not None else "N/A"
            if weighted_score >= cfg.entry_threshold:
                reason_codes.append("ENTRY_BLOCKED_BY_VOLATILITY")
                explanation = (
                    f"STAY OUT: Volatility risk veto triggered (ATR/Close {vol_str} >= "
                    f"{cfg.volatility_veto_threshold:.2%}), blocking entry even though weighted score "
                    f"{weighted_score:+.3f} met entry threshold ({cfg.entry_threshold:+.2f}) "
                    f"with {top_label} ({top_contrib:+.3f})."
                )
            else:
                explanation = (
                    f"STAY OUT: Volatility risk veto triggered (ATR/Close {vol_str} >= "
                    f"{cfg.volatility_veto_threshold:.2%}) and weighted score {weighted_score:+.3f} "
                    f"is below entry threshold ({cfg.entry_threshold:+.2f})."
                )
        elif weighted_score >= cfg.entry_threshold:
            decision = "BUY"
            reason_codes = ["ENTRY_SIGNAL_CONFIRMED"]
            vol_str = f"{volatility_pct:.2%}" if volatility_pct is not None else "N/A"
            explanation = (
                f"BUY: Weighted score {weighted_score:+.3f} met entry threshold "
                f"({cfg.entry_threshold:+.2f}) and cleared the volatility gate "
                f"({vol_str} < {cfg.volatility_veto_threshold:.2%}), led by {top_label} ({top_contrib:+.3f})."
            )
        else:
            decision = "STAY OUT"
            reason_codes = ["SCORE_BELOW_ENTRY_THRESHOLD"]
            explanation = (
                f"STAY OUT: Weighted score {weighted_score:+.3f} is below entry threshold "
                f"({cfg.entry_threshold:+.2f}), led by {top_label} ({top_contrib:+.3f})."
            )

    return {
        "date": date_str,
        "decision": decision,
        "weighted_score": weighted_score,
        "entry_threshold": cfg.entry_threshold,
        "exit_threshold": cfg.exit_threshold,
        "position_status": "LONG" if has_position else "FLAT",
        "risk_veto": {
            "active": bool(veto_reasons),
            "reasons": veto_reasons,
            "volatility_pct": volatility_pct,
            "volatility_threshold": cfg.volatility_veto_threshold,
        },
        "factor_breakdown": {
            **directional_breakdown,
            "volatility_risk_gate": {
                "atr_14": atr_14,
                "volatility_pct": volatility_pct,
                "threshold": cfg.volatility_veto_threshold,
                "veto_triggered": volatility_veto,
            },
        },
        "risk_preview": compute_risk_preview(close_price, equity, cfg),
        "reason_codes": reason_codes,
        "explanation": explanation,
    }


def _summarize_split(df_split: pd.DataFrame, cfg: StrategyConfig) -> dict[str, Any]:
    counts = {
        "rows": int(len(df_split)),
        "BUY": 0,
        "STAY OUT": 0,
        "VOLATILITY_RISK_VETO": 0,
        "ENTRY_BLOCKED_BY_VOLATILITY": 0,
    }
    sample_buy: dict[str, Any] | None = None
    sample_veto: dict[str, Any] | None = None

    for _, row in df_split.iterrows():
        res = evaluate_decision(row, has_position=False, equity=10000.0, current_drawdown_pct=0.0, config=cfg)
        counts[res["decision"]] += 1
        if "VOLATILITY_RISK_VETO" in res["reason_codes"]:
            counts["VOLATILITY_RISK_VETO"] += 1
            if sample_veto is None:
                sample_veto = res
        if "ENTRY_BLOCKED_BY_VOLATILITY" in res["reason_codes"]:
            counts["ENTRY_BLOCKED_BY_VOLATILITY"] += 1
        if res["decision"] == "BUY" and sample_buy is None:
            sample_buy = res

    return {"counts": counts, "sample_buy": sample_buy, "sample_veto": sample_veto}


if __name__ == "__main__":
    cfg = StrategyConfig()
    raw_df = load_ohlcv(use_cache_only=True)
    factored_df = compute_factors(raw_df)
    splits, _ = split_chronological(factored_df)

    # Inspect Development and Validation splits ONLY (Unseen Final Test remains locked).
    dev_summary = _summarize_split(splits["development"], cfg)
    val_summary = _summarize_split(splits["validation"], cfg)

    sample_buy = val_summary["sample_buy"] or dev_summary["sample_buy"]
    sample_veto = val_summary["sample_veto"] or dev_summary["sample_veto"]

    report = {
        "config_hash": cfg.config_hash(),
        "config": cfg.model_dump(),
        "development_signals": dev_summary["counts"],
        "validation_signals": val_summary["counts"],
        "sample_buy_decision": sample_buy,
        "sample_volatility_veto_decision": sample_veto,
    }
    print(json.dumps(report, indent=2))
