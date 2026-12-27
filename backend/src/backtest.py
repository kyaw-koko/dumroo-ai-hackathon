"""Deterministic historical backtester, 3-model validation ablation, and results.json export.

Execution rule: signals computed on day t close execute at day t+1 open with slippage and
commission. Same-candle SL+TP hits conservatively assume Stop-Loss triggered first.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

from data import DEFAULT_TICKER, PRICE_CONVENTION, load_ohlcv, split_chronological
from decision import StrategyConfig, compute_risk_preview, evaluate_decision
from factors import compute_factors

DEFAULT_RESULTS_PATH = Path(__file__).resolve().parents[2] / "data" / "results.json"


def _compute_monthly_returns(
    equity_curve: list[dict[str, Any]],
    initial_capital: float,
    monthly_target_pct: float,
) -> tuple[list[dict[str, Any]], int, int, float]:
    if not equity_curve or initial_capital <= 0.0:
        return [], 0, 0, 0.0

    month_end_equity: dict[str, float] = {}
    for point in equity_curve:
        month_end_equity[point["date"][:7]] = float(point["equity"])

    rows: list[dict[str, Any]] = []
    prev_equity = float(initial_capital)
    hits = 0

    for month, end_eq in month_end_equity.items():
        ret = (end_eq - prev_equity) / prev_equity if prev_equity > 0.0 else 0.0
        target_met = ret >= monthly_target_pct
        if target_met:
            hits += 1
        rows.append(
            {
                "month": month,
                "start_equity": round(prev_equity, 2),
                "end_equity": round(end_eq, 2),
                "return_pct": round(ret, 6),
                "target_pct": monthly_target_pct,
                "target_met": target_met,
            }
        )
        prev_equity = end_eq

    total_months = len(rows)
    achievement_pct = round(hits / total_months, 6) if total_months > 0 else 0.0
    return rows, hits, total_months, achievement_pct


def run_backtest(
    df_split: pd.DataFrame,
    config: StrategyConfig | None = None,
    initial_capital: float = 10000.0,
    dataset_label: str = "VALIDATION",
) -> dict[str, Any]:
    """Simulate Day t Close -> Day t+1 Open trading with costs, SL/TP, and drawdown halt."""
    if df_split.empty:
        raise ValueError(f"Cannot run backtest on empty {dataset_label} dataframe.")

    cfg = config or StrategyConfig()
    df = df_split.reset_index(drop=True)
    n = len(df)

    cash = float(initial_capital)
    shares = 0
    peak_equity = float(initial_capital)
    max_drawdown_pct = 0.0
    total_fees_paid = 0.0

    pending_order: dict[str, Any] | None = None
    open_trade: dict[str, Any] | None = None
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []
    daily_decisions: list[dict[str, Any]] = []

    # Apples-to-apples Buy-and-Hold benchmark starting at Day 0 Open with identical costs.
    day0_open = float(df["open"].iloc[0])
    bh_exec_price = day0_open * (1.0 + cfg.slippage_pct)
    bh_shares = math.floor(initial_capital / (bh_exec_price * (1.0 + cfg.commission_pct))) if bh_exec_price > 0.0 else 0
    bh_cash = float(initial_capital) - (bh_shares * bh_exec_price * (1.0 + cfg.commission_pct))

    for idx, row in df.iterrows():
        is_last_day = idx == n - 1
        date_str = str(row["date"])
        open_p = float(row["open"])
        high_p = float(row["high"])
        low_p = float(row["low"])
        close_p = float(row["close"])
        closed_intraday_idx: int | None = None

        # 1. Execute pending signal from Day t-1 Close at Day t Open.
        if pending_order is not None:
            action = pending_order["action"]
            if action == "BUY" and shares == 0:
                exec_price = open_p * (1.0 + cfg.slippage_pct)
                preview = compute_risk_preview(exec_price, cash, cfg)
                max_cash_shares = (
                    math.floor(cash / (exec_price * (1.0 + cfg.commission_pct)))
                    if exec_price > 0.0
                    else 0
                )
                qty = max(0, min(int(preview["position_size_shares"]), max_cash_shares))
                if qty > 0:
                    entry_fee = qty * exec_price * cfg.commission_pct
                    cash -= qty * exec_price + entry_fee
                    total_fees_paid += entry_fee
                    shares = qty
                    open_trade = {
                        "entry_date": date_str,
                        "quantity": qty,
                        "entry_price": exec_price,
                        "entry_fee": entry_fee,
                        "stop_loss_price": exec_price * (1.0 - cfg.stop_loss_pct),
                        "take_profit_price": exec_price * (1.0 + cfg.take_profit_pct),
                        "entry_score": pending_order["score"],
                        "entry_reason_codes": pending_order["reason_codes"],
                    }
            elif action == "SELL" and shares > 0 and open_trade is not None:
                exec_price = open_p * (1.0 - cfg.slippage_pct)
                exit_fee = shares * exec_price * cfg.commission_pct
                cash += shares * exec_price - exit_fee
                total_fees_paid += exit_fee
                fees = open_trade["entry_fee"] + exit_fee
                net_pnl = (exec_price - open_trade["entry_price"]) * shares - fees
                cost_basis = open_trade["entry_price"] * shares + open_trade["entry_fee"]
                trades.append(
                    {
                        "trade_id": f"{dataset_label}-{len(trades) + 1}",
                        "entry_date": open_trade["entry_date"],
                        "exit_date": date_str,
                        "action": "LONG",
                        "quantity": int(shares),
                        "entry_price": round(open_trade["entry_price"], 4),
                        "exit_price": round(exec_price, 4),
                        "fees": round(fees, 2),
                        "net_pnl": round(net_pnl, 2),
                        "return_pct": round(net_pnl / cost_basis, 6) if cost_basis > 0.0 else 0.0,
                        "exit_reason": "SIGNAL_EXIT",
                        "entry_score": open_trade["entry_score"],
                        "exit_score": pending_order["score"],
                        "entry_reason_codes": open_trade["entry_reason_codes"],
                        "exit_reason_codes": pending_order["reason_codes"],
                    }
                )
                shares = 0
                open_trade = None
            pending_order = None

        # 2. Intraday Stop-Loss / Take-Profit check on held position.
        if shares > 0 and open_trade is not None:
            sl_hit = low_p <= open_trade["stop_loss_price"]
            tp_hit = high_p >= open_trade["take_profit_price"]
            if sl_hit or tp_hit:
                if sl_hit and tp_hit:
                    # Conservative rule: if both SL and TP occur in one daily bar, assume SL hit first.
                    raw_exit = min(open_p, open_trade["stop_loss_price"])
                    exit_reason = "STOP_LOSS_CONSERVATIVE"
                    exit_codes = ["INTRADAY_STOP_LOSS_AND_TAKE_PROFIT_CONSERVATIVE"]
                elif sl_hit:
                    raw_exit = min(open_p, open_trade["stop_loss_price"])
                    exit_reason = "STOP_LOSS"
                    exit_codes = ["INTRADAY_STOP_LOSS"]
                else:
                    raw_exit = max(open_p, open_trade["take_profit_price"])
                    exit_reason = "TAKE_PROFIT"
                    exit_codes = ["INTRADAY_TAKE_PROFIT"]

                exec_price = raw_exit * (1.0 - cfg.slippage_pct)
                exit_fee = shares * exec_price * cfg.commission_pct
                cash += shares * exec_price - exit_fee
                total_fees_paid += exit_fee
                fees = open_trade["entry_fee"] + exit_fee
                net_pnl = (exec_price - open_trade["entry_price"]) * shares - fees
                cost_basis = open_trade["entry_price"] * shares + open_trade["entry_fee"]
                trades.append(
                    {
                        "trade_id": f"{dataset_label}-{len(trades) + 1}",
                        "entry_date": open_trade["entry_date"],
                        "exit_date": date_str,
                        "action": "LONG",
                        "quantity": int(shares),
                        "entry_price": round(open_trade["entry_price"], 4),
                        "exit_price": round(exec_price, 4),
                        "fees": round(fees, 2),
                        "net_pnl": round(net_pnl, 2),
                        "return_pct": round(net_pnl / cost_basis, 6) if cost_basis > 0.0 else 0.0,
                        "exit_reason": exit_reason,
                        "entry_score": open_trade["entry_score"],
                        "exit_score": None,
                        "entry_reason_codes": open_trade["entry_reason_codes"],
                        "exit_reason_codes": exit_codes,
                    }
                )
                closed_intraday_idx = len(trades) - 1
                shares = 0
                open_trade = None

        # 3. Mark-to-market daily equity & drawdown.
        equity = cash + shares * close_p
        peak_equity = max(peak_equity, equity)
        drawdown_pct = ((peak_equity - equity) / peak_equity) if peak_equity > 0.0 else 0.0
        max_drawdown_pct = max(max_drawdown_pct, drawdown_pct)

        # 4. End-of-day causal signal evaluation for Day t+1 Open.
        decision_obj = evaluate_decision(
            row,
            has_position=(shares > 0),
            equity=equity,
            current_drawdown_pct=drawdown_pct,
            config=cfg,
        )
        if closed_intraday_idx is not None:
            trades[closed_intraday_idx]["exit_score"] = decision_obj["weighted_score"]

        daily_decisions.append({**decision_obj, "split_label": dataset_label})

        if not is_last_day:
            if decision_obj["decision"] == "BUY":
                pending_order = {
                    "action": "BUY",
                    "signal_date": date_str,
                    "score": decision_obj["weighted_score"],
                    "reason_codes": decision_obj["reason_codes"],
                }
            elif decision_obj["decision"] == "SELL":
                pending_order = {
                    "action": "SELL",
                    "signal_date": date_str,
                    "score": decision_obj["weighted_score"],
                    "reason_codes": decision_obj["reason_codes"],
                }

        bh_equity = bh_cash + bh_shares * close_p
        equity_curve.append(
            {
                "date": date_str,
                "equity": round(equity, 2),
                "buy_and_hold_equity": round(bh_equity, 2),
                "drawdown_pct": round(drawdown_pct, 6),
                "position_shares": int(shares),
            }
        )

    final_equity = float(equity_curve[-1]["equity"])
    bh_final_equity = float(equity_curve[-1]["buy_and_hold_equity"])
    net_profit = round(final_equity - initial_capital, 2)
    total_return_pct = round((final_equity - initial_capital) / initial_capital, 6)
    bh_return_pct = round((bh_final_equity - initial_capital) / initial_capital, 6)
    excess_return_pct = round(total_return_pct - bh_return_pct, 6)

    closed_trades_count = len(trades)
    winning_trades = sum(1 for t in trades if t["net_pnl"] > 0.0)
    losing_trades = sum(1 for t in trades if t["net_pnl"] <= 0.0)
    if closed_trades_count > 0:
        win_rate: float | None = round(winning_trades / closed_trades_count, 6)
        win_rate_display = f"{win_rate:.1%}"
    else:
        win_rate = None
        win_rate_display = "N/A — No closed trades"

    monthly_returns, monthly_hits, total_months, monthly_ach_pct = _compute_monthly_returns(
        equity_curve,
        initial_capital,
        cfg.monthly_profit_target_pct,
    )

    open_position_info: dict[str, Any] | None = None
    if shares > 0 and open_trade is not None:
        last_close = float(df["close"].iloc[-1])
        open_position_info = {
            "entry_date": open_trade["entry_date"],
            "quantity": int(shares),
            "entry_price": round(open_trade["entry_price"], 4),
            "mark_price": round(last_close, 4),
            "unrealized_pnl": round((last_close - open_trade["entry_price"]) * shares - open_trade["entry_fee"], 2),
        }

    return {
        "dataset_type": dataset_label,
        "config_hash": cfg.config_hash(),
        "start_date": str(df["date"].iloc[0]),
        "end_date": str(df["date"].iloc[-1]),
        "trading_days": n,
        "initial_capital": round(float(initial_capital), 2),
        "final_equity": round(final_equity, 2),
        "net_profit": net_profit,
        "total_return_pct": total_return_pct,
        "buy_and_hold_final_equity": round(bh_final_equity, 2),
        "buy_and_hold_return_pct": bh_return_pct,
        "excess_return_pct": excess_return_pct,
        "closed_trades_count": closed_trades_count,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate": win_rate,
        "win_rate_display": win_rate_display,
        "max_drawdown_pct": round(max_drawdown_pct, 6),
        "total_fees_paid": round(total_fees_paid, 2),
        "has_open_position": shares > 0,
        "open_position": open_position_info,
        "monthly_target_pct": cfg.monthly_profit_target_pct,
        "monthly_target_hit_count": monthly_hits,
        "total_months": total_months,
        "monthly_target_achievement_pct": monthly_ach_pct,
        "monthly_returns": monthly_returns,
        "equity_curve": equity_curve,
        "trade_ledger": trades,
        "daily_decisions": daily_decisions,
    }


def _ablation_config(base_config: StrategyConfig, drop_key: str) -> StrategyConfig:
    remaining = {k: (0.0 if k == drop_key else v) for k, v in base_config.weights.items()}
    rem_sum = sum(remaining.values())
    if rem_sum <= 0.0:
        raise ValueError(f"Cannot drop {drop_key!r}: remaining weights sum to 0.")
    normalized = {k: (0.0 if k == drop_key else v / rem_sum) for k, v in remaining.items()}
    return base_config.model_copy(update={"weights": StrategyConfig._validate_weights(normalized)})


def run_ablation_validation(
    val_df: pd.DataFrame,
    base_config: StrategyConfig | None = None,
    initial_capital: float = 10000.0,
) -> list[dict[str, Any]]:
    """Run 3-model mini ablation strictly on the Validation split."""
    cfg = base_config or StrategyConfig()
    variants = [
        ("Full 5-Factor Model", cfg),
        ("Without Bonus (Breakout Conviction)", _ablation_config(cfg, "breakout_conviction")),
        ("Without Momentum (RSI14)", _ablation_config(cfg, "momentum")),
    ]

    results: list[dict[str, Any]] = []
    full_return: float | None = None

    for name, variant_cfg in variants:
        report = run_backtest(
            val_df,
            config=variant_cfg,
            initial_capital=initial_capital,
            dataset_label="VALIDATION",
        )
        if full_return is None:
            full_return = report["total_return_pct"]
        results.append(
            {
                "model_variant": name,
                "weights": variant_cfg.weights,
                "config_hash": variant_cfg.config_hash(),
                "net_profit": report["net_profit"],
                "total_return_pct": report["total_return_pct"],
                "delta_return_vs_full_pct": round(report["total_return_pct"] - full_return, 6),
                "win_rate": report["win_rate"],
                "win_rate_display": report["win_rate_display"],
                "max_drawdown_pct": report["max_drawdown_pct"],
                "closed_trades_count": report["closed_trades_count"],
            }
        )

    return results


def _opt_float(val: Any) -> float | None:
    if val is None or pd.isna(val):
        return None
    return round(float(val), 4)


def generate_full_results_snapshot(
    config: StrategyConfig | None = None,
    output_path: Path | str = DEFAULT_RESULTS_PATH,
    initial_capital: float = 10000.0,
    use_cache_only: bool = True,
) -> dict[str, Any]:
    """Run Validation, Validation Ablation, and Frozen Unseen Test, then export results.json."""
    cfg = config or StrategyConfig()
    # Freeze config hash BEFORE touching the unseen split.
    frozen_config_hash = cfg.config_hash()

    raw_df = load_ohlcv(use_cache_only=use_cache_only)
    factored_df = compute_factors(raw_df)
    splits, data_summary = split_chronological(factored_df)

    dev_sim = run_backtest(
        splits["development"],
        config=cfg,
        initial_capital=initial_capital,
        dataset_label="DEVELOPMENT",
    )
    validation_full = run_backtest(
        splits["validation"],
        config=cfg,
        initial_capital=initial_capital,
        dataset_label="VALIDATION",
    )
    ablation_validation = run_ablation_validation(
        splits["validation"],
        base_config=cfg,
        initial_capital=initial_capital,
    )
    unseen_full = run_backtest(
        splits["unseen_final_test"],
        config=cfg,
        initial_capital=initial_capital,
        dataset_label="UNSEEN_FINAL_TEST",
    )

    all_decisions = (
        dev_sim["daily_decisions"]
        + validation_full["daily_decisions"]
        + unseen_full["daily_decisions"]
    )
    split_by_date = {d["date"]: d["split_label"] for d in all_decisions}

    price_series = [
        {
            "date": str(row["date"]),
            "open": round(float(row["open"]), 4),
            "high": round(float(row["high"]), 4),
            "low": round(float(row["low"]), 4),
            "close": round(float(row["close"]), 4),
            "volume": int(row["volume"]),
            "sma_20": _opt_float(row["sma_20"]),
            "sma_50": _opt_float(row["sma_50"]),
            "is_warmed_up": bool(row["is_warmed_up"]),
            "split_label": split_by_date[str(row["date"])],
        }
        for _, row in factored_df.iterrows()
    ]

    # Omit duplicated daily_decisions inside backtest sub-objects to keep results.json lean.
    validation_report = {k: v for k, v in validation_full.items() if k != "daily_decisions"}
    unseen_report = {
        **{k: v for k, v in unseen_full.items() if k != "daily_decisions"},
        "is_frozen_unseen": True,
        "is_locked": True,
        "config_hash": frozen_config_hash,
    }

    payload: dict[str, Any] = {
        "ticker": DEFAULT_TICKER,
        "price_convention": PRICE_CONVENTION,
        "config_hash": frozen_config_hash,
        "config": cfg.model_dump(),
        "data_summary": data_summary,
        "validation_backtest": validation_report,
        "ablation_validation": ablation_validation,
        "unseen_final_test": unseen_report,
        "price_series": price_series,
        "daily_decisions": all_decisions,
    }

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    # allow_nan=False enforces strict RFC-8259 JSON with zero NaN/Infinity leakage.
    serialized = json.dumps(payload, indent=2, allow_nan=False)
    out_file.write_text(serialized, encoding="utf-8")
    return payload


if __name__ == "__main__":
    snapshot = generate_full_results_snapshot()
    val = snapshot["validation_backtest"]
    unseen = snapshot["unseen_final_test"]
    summary = {
        "config_hash": snapshot["config_hash"],
        "validation_kpis": {
            "date_range": f"{val['start_date']} -> {val['end_date']}",
            "initial_capital": val["initial_capital"],
            "final_equity": val["final_equity"],
            "net_profit": val["net_profit"],
            "total_return_pct": val["total_return_pct"],
            "buy_and_hold_return_pct": val["buy_and_hold_return_pct"],
            "excess_return_pct": val["excess_return_pct"],
            "closed_trades_count": val["closed_trades_count"],
            "win_rate_display": val["win_rate_display"],
            "max_drawdown_pct": val["max_drawdown_pct"],
            "total_fees_paid": val["total_fees_paid"],
            "has_open_position": val["has_open_position"],
            "monthly_target_hits": f"{val['monthly_target_hit_count']}/{val['total_months']}",
        },
        "ablation_validation": snapshot["ablation_validation"],
        "unseen_final_test_kpis": {
            "is_frozen_unseen": unseen["is_frozen_unseen"],
            "config_hash": unseen["config_hash"],
            "date_range": f"{unseen['start_date']} -> {unseen['end_date']}",
            "initial_capital": unseen["initial_capital"],
            "final_equity": unseen["final_equity"],
            "net_profit": unseen["net_profit"],
            "total_return_pct": unseen["total_return_pct"],
            "buy_and_hold_return_pct": unseen["buy_and_hold_return_pct"],
            "excess_return_pct": unseen["excess_return_pct"],
            "closed_trades_count": unseen["closed_trades_count"],
            "win_rate_display": unseen["win_rate_display"],
            "max_drawdown_pct": unseen["max_drawdown_pct"],
            "total_fees_paid": unseen["total_fees_paid"],
            "has_open_position": unseen["has_open_position"],
            "monthly_target_hits": f"{unseen['monthly_target_hit_count']}/{unseen['total_months']}",
        },
        "results_json_bytes": DEFAULT_RESULTS_PATH.stat().st_size,
    }
    print(json.dumps(summary, indent=2))
