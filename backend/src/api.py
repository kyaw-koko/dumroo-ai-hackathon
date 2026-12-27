"""Read-only FastAPI backend serving frozen Trading Decision Lab artifacts.

Loads data/results.json once into memory so every endpoint stays deterministic, fast,
and strictly aligned with the frozen Unseen Final Test config_hash.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

try:
    from ai_analyst import analyze_backtest, analyze_decision
except ImportError:
    from backend.src.ai_analyst import analyze_backtest, analyze_decision

RESULTS_PATH = Path(__file__).resolve().parents[2] / "data" / "results.json"
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATA_SOURCE_LABEL = "Simulated / Historical Daily OHLCV (yfinance cached)"
CHART_WINDOW_DAYS = 180
RECENT_DECISIONS_DAYS = 10

_STORE: dict[str, Any] | None = None


def _build_store(results_path: Path = RESULTS_PATH) -> dict[str, Any]:
    if not results_path.exists():
        raise FileNotFoundError(f"Frozen results artifact not found at {results_path}")

    snapshot = json.loads(results_path.read_text(encoding="utf-8"))
    daily_decisions: list[dict[str, Any]] = snapshot["daily_decisions"]
    price_series: list[dict[str, Any]] = snapshot["price_series"]

    decisions_by_date: dict[str, dict[str, Any]] = {}
    index_by_date: dict[str, int] = {}
    for idx, item in enumerate(daily_decisions):
        date_str = item["date"]
        decisions_by_date[date_str] = item
        index_by_date[date_str] = idx

    warmed_dates = [bar["date"] for bar in price_series if bar.get("is_warmed_up")]
    compact_prices = [
        {
            "date": bar["date"],
            "close": bar["close"],
            "sma_20": bar["sma_20"],
            "sma_50": bar["sma_50"],
            "split": bar["split_label"],
        }
        for bar in price_series
    ]

    return {
        "snapshot": snapshot,
        "decisions_by_date": decisions_by_date,
        "index_by_date": index_by_date,
        "warmed_dates": warmed_dates,
        "compact_prices": compact_prices,
    }


def _get_store() -> dict[str, Any]:
    global _STORE
    if _STORE is None:
        _STORE = _build_store()
    return _STORE


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    _get_store()
    yield


app = FastAPI(
    title="Trading Decision Lab API",
    version="1.0.0",
    description="Read-only historical simulation API for AAPL 5-Factor Trading Decision Lab.",
    lifespan=_lifespan,
)

_allowed_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
_extra_origin = os.getenv("FRONTEND_ORIGIN", "").strip().rstrip("/")
if _extra_origin and _extra_origin != "*":
    _allowed_origins.append(_extra_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    ticker: Literal["AAPL"] = "AAPL"
    mode: Literal["decision", "backtest"]
    date: str | None = None
    dataset: Literal["VALIDATION", "UNSEEN_FINAL_TEST"] | None = None
    question: str | None = Field(default=None, max_length=240)


@app.exception_handler(Exception)
async def _unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def _validate_ticker(ticker: str) -> str:
    normalized = ticker.strip().upper()
    if normalized != "AAPL":
        raise HTTPException(status_code=400, detail="Unsupported ticker. Only 'AAPL' is allowed.")
    return normalized


def _resolve_date(date: str | None, store: dict[str, Any]) -> str:
    if date is None:
        return store["warmed_dates"][-1]
    if not DATE_PATTERN.match(date):
        raise HTTPException(status_code=400, detail="Invalid date format. Expected YYYY-MM-DD.")
    if date not in store["decisions_by_date"]:
        raise HTTPException(status_code=404, detail=f"Date '{date}' not found in dataset.")
    return date


@app.get("/api/health")
def get_health() -> dict[str, Any]:
    store = _get_store()
    snap = store["snapshot"]
    dq = snap["data_summary"]["data_quality"]
    return {
        "status": "ok",
        "ticker": snap["ticker"],
        "config_hash": snap["config_hash"],
        "data_range": {
            "start_date": dq["start_date"],
            "end_date": dq["end_date"],
            "total_rows": dq["row_count"],
        },
        "available_dates_count": len(store["warmed_dates"]),
    }


@app.get("/api/dashboard")
def get_dashboard(
    ticker: str = Query("AAPL"),
    date: str | None = Query(None),
) -> dict[str, Any]:
    normalized_ticker = _validate_ticker(ticker)
    store = _get_store()
    selected_date = _resolve_date(date, store)
    idx = store["index_by_date"][selected_date]
    decision_snapshot = store["decisions_by_date"][selected_date]

    recent_start = max(0, idx - RECENT_DECISIONS_DAYS + 1)
    recent_decisions = [
        {
            "date": item["date"],
            "decision": item["decision"],
            "weighted_score": item["weighted_score"],
            "risk_veto_active": item["risk_veto"]["active"],
        }
        for item in store["snapshot"]["daily_decisions"][recent_start : idx + 1]
    ]

    chart_start = max(0, idx - CHART_WINDOW_DAYS + 1)
    price_series = store["compact_prices"][chart_start : idx + 1]

    return {
        "selected_date": selected_date,
        "split_label": decision_snapshot["split_label"],
        "ticker": normalized_ticker,
        "simulation_mode": True,
        "data_source_label": DATA_SOURCE_LABEL,
        "decision_snapshot": decision_snapshot,
        "recent_decisions": recent_decisions,
        "price_series": price_series,
        "available_dates": store["warmed_dates"],
    }


_KPI_KEYS = (
    "start_date",
    "end_date",
    "trading_days",
    "initial_capital",
    "final_equity",
    "net_profit",
    "total_return_pct",
    "buy_and_hold_final_equity",
    "buy_and_hold_return_pct",
    "excess_return_pct",
    "closed_trades_count",
    "winning_trades",
    "losing_trades",
    "win_rate",
    "win_rate_display",
    "max_drawdown_pct",
    "total_fees_paid",
    "has_open_position",
    "open_position",
    "monthly_target_pct",
    "monthly_target_hit_count",
    "total_months",
    "monthly_target_achievement_pct",
)


def _extract_backtest_summary(
    snap: dict[str, Any],
    dataset: Literal["VALIDATION", "UNSEEN_FINAL_TEST"],
) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg = snap["config"]
    is_unseen = dataset == "UNSEEN_FINAL_TEST"
    report = snap["unseen_final_test"] if is_unseen else snap["validation_backtest"]
    summary = {
        "ticker": snap["ticker"],
        "dataset": dataset,
        "is_frozen_unseen": is_unseen,
        "config_hash": report["config_hash"],
        "kpis": {k: report[k] for k in _KPI_KEYS},
        "cost_assumptions": {
            "commission_pct": cfg["commission_pct"],
            "slippage_pct": cfg["slippage_pct"],
        },
        "ablation_validation": None if is_unseen else snap["ablation_validation"],
    }
    return summary, report


@app.get("/api/backtest")
def get_backtest(
    ticker: str = Query("AAPL"),
    dataset: Literal["VALIDATION", "UNSEEN_FINAL_TEST"] = Query("VALIDATION"),
) -> dict[str, Any]:
    normalized_ticker = _validate_ticker(ticker)
    store = _get_store()
    summary, report = _extract_backtest_summary(store["snapshot"], dataset)
    return {
        **summary,
        "ticker": normalized_ticker,
        "equity_curve": report["equity_curve"],
        "monthly_returns": report["monthly_returns"],
        "trade_ledger": report["trade_ledger"],
    }


@app.post("/api/ai/analyze")
def post_ai_analyze(req: AnalyzeRequest) -> dict[str, Any]:
    store = _get_store()
    if req.mode == "decision":
        if not req.date:
            raise HTTPException(status_code=422, detail="date is required when mode is 'decision'.")
        resolved_date = _resolve_date(req.date, store)
        result = analyze_decision(store["decisions_by_date"][resolved_date], question=req.question)
        return {"ticker": req.ticker, "mode": req.mode, "date": resolved_date, **result}

    if req.dataset is None:
        raise HTTPException(status_code=422, detail="dataset is required when mode is 'backtest'.")
    summary, report = _extract_backtest_summary(store["snapshot"], req.dataset)
    compact_context = {
        **summary,
        "monthly_returns": report["monthly_returns"],
        "trade_summary": {
            "closed_trades_count": report["closed_trades_count"],
            "trades": [
                {
                    "trade_id": t["trade_id"],
                    "entry_date": t["entry_date"],
                    "exit_date": t["exit_date"],
                    "net_pnl": t["net_pnl"],
                    "return_pct": t["return_pct"],
                    "exit_reason": t["exit_reason"],
                }
                for t in report["trade_ledger"]
            ],
        },
    }
    result = analyze_backtest(compact_context, question=req.question)
    return {"ticker": req.ticker, "mode": req.mode, "dataset": req.dataset, **result}


@app.get("/api/strategy")
def get_strategy(ticker: str = Query("AAPL")) -> dict[str, Any]:
    normalized_ticker = _validate_ticker(ticker)
    store = _get_store()
    snap = store["snapshot"]
    weights = snap["config"]["weights"]

    factor_definitions = [
        {
            "key": "trend",
            "name": "Trend (EMA20 vs EMA50)",
            "role": "Directional",
            "weight": weights["trend"],
            "formula": "clip(((EMA20 - EMA50) / EMA50) / 0.05, -1, +1)",
            "rationale": "Captures medium-term trend direction; avoids counter-trend entries in sustained downtrends.",
        },
        {
            "key": "momentum",
            "name": "Momentum (RSI14)",
            "role": "Directional",
            "weight": weights["momentum"],
            "formula": "clip((RSI14 - 50) / 25, -1, +1)",
            "rationale": "Measures recent buying/selling impulse using Wilder's 14-day smoothed relative strength.",
        },
        {
            "key": "volume",
            "name": "Volume Confirmation",
            "role": "Confirmation",
            "weight": weights["volume"],
            "formula": "sign(Close_t - Close_{t-1}) * clip((Volume / SMA20(Volume) - 0.8) / 1.2, 0, 1)",
            "rationale": "Distinguishes institutional accumulation on up days from heavy distribution on down days.",
        },
        {
            "key": "breakout_conviction",
            "name": "Bonus: Breakout Conviction",
            "role": "Bonus Confirmation",
            "weight": weights["breakout_conviction"],
            "formula": "clip(0.6 * prior_20d_channel_pos + 0.4 * intraday_close_loc, -1, +1)",
            "rationale": "Rewards breakouts that hold near the day's high while filtering weak intraday fade spikes.",
        },
        {
            "key": "volatility_risk_gate",
            "name": "Volatility Risk Gate (ATR14 / Close)",
            "role": "Separate Risk Gate (Never Weighted)",
            "weight": None,
            "formula": f"ATR14 / Close >= {snap['config']['volatility_veto_threshold']:.3f} -> VOLATILITY_RISK_VETO (STAY OUT)",
            "rationale": "High volatility reflects risk rather than bearish direction; vetoes new entries during turbulent regimes.",
        },
    ]

    limitations = [
        {
            "title": "Single-Stock Concentration (AAPL Only)",
            "detail": "Evaluates AAPL exclusively; provides no cross-asset diversification or sector hedge.",
        },
        {
            "title": "Daily OHLCV Resolution",
            "detail": "Uses daily adjusted bars with Day t Close -> Day t+1 Open execution; ignores intraday microstructure.",
        },
        {
            "title": "Simplified Cost & Same-Candle SL/TP Model",
            "detail": "Assumes flat 0.10% commission + 0.05% slippage per side and conservatively resolves same-bar SL+TP hits as Stop-Loss first.",
        },
        {
            "title": "Fixed Rules vs. Strong Bull Benchmark",
            "detail": "Conservative 1% per-trade risk sizing keeps exposure around ~25% of equity, trailing Buy-and-Hold in strong secular uptrends.",
        },
        {
            "title": "Limited Sample Size (~3 Years / ~151 Days per Test Split)",
            "detail": "Validation and Unseen splits cover ~7 months each, so rare market regimes may be underrepresented.",
        },
        {
            "title": "Read-Only AI Research Analyst Isolation",
            "detail": "Optional Gemini commentary (/api/ai/analyze) only summarizes frozen engine outputs and cannot modify signals, weights, or risk vetoes.",
        },
    ]

    ai_log = [
        {
            "area": "Data Ingestion (data.py)",
            "ai_used_for": "Drafting yfinance download, MultiIndex column flattening, and CSV cache fallback.",
            "issue_caught": "Newer yfinance versions return MultiIndex columns and tz-aware DatetimeIndex; raw cache overwrite risk if cleaned frame is empty.",
            "fix_applied": "Added explicit level xs/flattening, strftime date normalization, and empty-frame guard before writing aapl_daily.csv.",
        },
        {
            "area": "Decision Guardrails (decision.py)",
            "ai_used_for": "Implementing Pydantic StrategyConfig validation and deterministic explanation templates.",
            "issue_caught": "Code review spotted that bool(float('nan')) evaluates to True in Python on is_warmed_up.",
            "fix_applied": "Added pd.notna(row['is_warmed_up']) guard and unit test for NaN warm-up values.",
        },
        {
            "area": "Quant Methodology (factors.py / decision.py)",
            "ai_used_for": "Scaffolding factor math and explanation formatting.",
            "issue_caught": "Rejected using runtime LLM APIs for signals or explanations to prevent hallucinations, latency, and look-ahead bias.",
            "fix_applied": "Enforced 100% deterministic Python math and template strings grounded in exact factor contributions.",
        },
        {
            "area": "Scope Control & Unseen Integrity (backtest.py)",
            "ai_used_for": "Structuring backtest loop, 3-model ablation, and results.json export.",
            "issue_caught": "Validation ablation showed simplified variants slightly beat full model return; resisted tuning parameters after Unseen run.",
            "fix_applied": "Cut Plan B multi-stock features, froze SHA-256 config_hash prior to Unseen execution, and reported Unseen results unmodified.",
        },
    ]

    return {
        "ticker": normalized_ticker,
        "market": "US Equities (NASDAQ)",
        "data_overview": snap["data_summary"],
        "config": {**snap["config"], "config_hash": snap["config_hash"]},
        "factor_definitions": factor_definitions,
        "limitations": limitations,
        "ai_log": ai_log,
    }
