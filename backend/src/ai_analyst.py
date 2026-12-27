"""Read-only grounded AI Research Analyst powered by Gemini REST (via httpx).

Never alters trading signals, weighted scores, or risk vetoes. Automatically falls back
to a deterministic rule-based summary if GEMINI_API_KEY is absent or the API fails.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = REPO_ROOT / ".env"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
REQUEST_TIMEOUT_SEC = 12.0

LIVE_DISCLAIMER = (
    "Read-only AI commentary grounded in deterministic engine outputs. "
    "Does not control signals or risk gates."
)
FALLBACK_DISCLAIMER = (
    "Read-only explanation generated from deterministic rules (no live LLM response)."
)

SYSTEM_PROMPT = """You are a strictly read-only quantitative research assistant for Trading Decision Lab.
Rules:
1. Cite ONLY numbers and facts present in the provided JSON payload.
2. NEVER alter, override, or question the trading decision, weighted score, or risk veto.
3. NEVER describe the weighted score as a "probability of profit" or "confidence %".
4. NEVER give live financial advice, brokerage instructions, or future price predictions.
5. Return strict JSON with exact keys:
   - "summary": string (1-2 concise sentences)
   - "bullets": array of 3 to 4 short, grounded bullet strings."""


def load_repo_env(env_path: Path = ENV_PATH) -> None:
    """Load key=value pairs from .env into os.environ only when not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        if key and key not in os.environ:
            os.environ[key] = val


def _clean_question(question: str | None) -> str | None:
    if question is None:
        return None
    stripped = question.strip()
    return stripped[:240] if stripped else None


def _is_usable_api_key(api_key: str | None) -> bool:
    if not api_key:
        return False
    cleaned = api_key.strip()
    if not cleaned or cleaned.lower().startswith("your_"):
        return False
    return True


def _deterministic_decision_fallback(snapshot: dict[str, Any]) -> dict[str, Any]:
    date_str = snapshot["date"]
    decision = snapshot["decision"]
    score = float(snapshot["weighted_score"])
    entry_th = float(snapshot["entry_threshold"])
    exit_th = float(snapshot["exit_threshold"])
    pos_status = snapshot["position_status"]
    veto = snapshot["risk_veto"]
    fb = snapshot["factor_breakdown"]
    rp = snapshot["risk_preview"]

    directional_items = [
        ("Trend", fb["trend"]["contribution"]),
        ("Momentum", fb["momentum"]["contribution"]),
        ("Volume", fb["volume"]["contribution"]),
        ("Breakout Conviction", fb["breakout_conviction"]["contribution"]),
    ]
    valid_contribs = [(name, float(val)) for name, val in directional_items if val is not None]
    if valid_contribs:
        top_name, top_val = max(valid_contribs, key=lambda item: abs(item[1]))
        top_text = f"{top_name} ({top_val:+.3f} contribution)"
    else:
        top_text = "warm-up incomplete (scores unavailable)"

    vol_pct = veto.get("volatility_pct")
    vol_th = float(veto["volatility_threshold"])
    vol_str = f"{float(vol_pct):.2%}" if vol_pct is not None else "N/A"
    veto_state = f"ACTIVE ({', '.join(veto['reasons'])})" if veto["active"] else "CLEAR"

    summary = (
        f"On {date_str}, the deterministic engine emitted {decision} (position {pos_status}) "
        f"with weighted score {score:+.3f} against entry {entry_th:+.2f} / exit {exit_th:+.2f}."
    )
    bullets = [
        f"Primary directional driver: {top_text}; reason codes: {', '.join(snapshot['reason_codes'])}.",
        f"Volatility Risk Gate is {veto_state}: ATR14/Close is {vol_str} vs. {vol_th:.2%} threshold.",
        (
            f"Risk preview at ${rp['price']:.2f}: {rp['position_size_shares']} shares "
            f"(${rp['position_value']:.2f}, {rp['exposure_pct']:.1%} exposure), "
            f"SL ${rp['stop_loss_price']:.2f} (-{rp['stop_loss_pct']:.0%}), "
            f"TP ${rp['take_profit_price']:.2f} (+{rp['take_profit_pct']:.0%})."
        ),
    ]
    return {
        "source": "deterministic_fallback",
        "model": None,
        "disclaimer": FALLBACK_DISCLAIMER,
        "summary": summary,
        "bullets": bullets,
    }


def _deterministic_backtest_fallback(summary_payload: dict[str, Any]) -> dict[str, Any]:
    dataset = summary_payload["dataset"]
    kpis = summary_payload["kpis"]
    costs = summary_payload["cost_assumptions"]
    ablation = summary_payload.get("ablation_validation")
    is_unseen = bool(summary_payload.get("is_frozen_unseen"))

    lock_note = "locked with frozen config_hash" if is_unseen else "Validation evaluation split"
    net_profit = float(kpis["net_profit"])
    net_profit_str = f"{'+' if net_profit >= 0 else '-'}${abs(net_profit):,.2f}"
    summary = (
        f"{dataset} ({kpis['start_date']} to {kpis['end_date']}, {lock_note}) recorded "
        f"net profit {net_profit_str} ({kpis['total_return_pct']:+.2%}) vs. "
        f"Buy-and-Hold {kpis['buy_and_hold_return_pct']:+.2%}."
    )
    bullets = [
        (
            f"Closed trades: {kpis['closed_trades_count']} ({kpis['winning_trades']} wins, "
            f"{kpis['losing_trades']} losses, win rate {kpis['win_rate_display']}); "
            f"max drawdown was {kpis['max_drawdown_pct']:.2%}."
        ),
        (
            f"Execution applied {costs['commission_pct']:.2%} commission + {costs['slippage_pct']:.2%} "
            f"slippage per side (${kpis['total_fees_paid']:.2f} total fees); "
            f"monthly +{kpis['monthly_target_pct']:.1%} target hit {kpis['monthly_target_hit_count']}/{kpis['total_months']} months."
        ),
    ]
    if ablation:
        ab_parts = [f"{a['model_variant']}: {a['total_return_pct']:+.2%}" for a in ablation]
        bullets.append(f"Validation 3-model ablation returns — {'; '.join(ab_parts)}.")
    else:
        bullets.append(
            f"Unseen Final Test remained frozen (config_hash {summary_payload['config_hash'][:12]}...) "
            f"with ablation disabled to prevent test-set leakage."
        )

    return {
        "source": "deterministic_fallback",
        "model": None,
        "disclaimer": FALLBACK_DISCLAIMER,
        "summary": summary,
        "bullets": bullets,
    }


def _parse_gemini_json(text: str) -> tuple[str, list[str]] | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            cleaned = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(cleaned)
    except Exception:
        return None

    if not isinstance(parsed, dict):
        return None
    summary = parsed.get("summary")
    bullets = parsed.get("bullets")
    if not isinstance(summary, str) or not summary.strip():
        return None
    if not isinstance(bullets, list):
        return None
    clean_bullets = [str(b).strip() for b in bullets if str(b).strip()]
    if not clean_bullets:
        return None
    combined_lower = (summary + " " + " ".join(clean_bullets)).lower()
    if "probability of profit" in combined_lower:
        return None
    return summary.strip(), clean_bullets[:4]


def _call_gemini(mode: str, context_payload: dict[str, Any], question: str | None) -> dict[str, Any] | None:
    load_repo_env()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not _is_usable_api_key(api_key):
        return None

    model = os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    url = GEMINI_ENDPOINT.format(model=model)
    user_content = {
        "mode": mode,
        "question": question or "Provide a concise, grounded quantitative summary of this payload.",
        "data": context_payload,
    }
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(user_content)}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    try:
        response = httpx.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=body,
            timeout=REQUEST_TIMEOUT_SEC,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None

    parsed = _parse_gemini_json(raw_text)
    if parsed is None:
        return None
    summary, bullets = parsed
    return {
        "source": "gemini_live",
        "model": model,
        "disclaimer": LIVE_DISCLAIMER,
        "summary": summary,
        "bullets": bullets,
    }


def analyze_decision(snapshot: dict[str, Any], question: str | None = None) -> dict[str, Any]:
    """Return read-only grounded commentary for a single verified decision snapshot."""
    clean_q = _clean_question(question)
    live = _call_gemini("decision", snapshot, clean_q)
    return live if live is not None else _deterministic_decision_fallback(snapshot)


def analyze_backtest(summary_payload: dict[str, Any], question: str | None = None) -> dict[str, Any]:
    """Return read-only grounded commentary for a compact Validation or Unseen summary."""
    clean_q = _clean_question(question)
    live = _call_gemini("backtest", summary_payload, clean_q)
    return live if live is not None else _deterministic_backtest_fallback(summary_payload)
