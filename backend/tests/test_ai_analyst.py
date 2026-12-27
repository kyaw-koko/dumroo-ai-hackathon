"""Tests for read-only grounded AI Research Analyst endpoint and fallback guarantees."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import ai_analyst  # noqa: E402
import api  # noqa: E402


def _disable_live_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_analyst, "load_repo_env", lambda *args, **kwargs: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_ai_analyze_decision_and_backtest_fallback_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    _disable_live_key(monkeypatch)

    with TestClient(api.app) as client:
        dec_res = client.post(
            "/api/ai/analyze",
            json={"ticker": "AAPL", "mode": "decision", "date": "2025-10-14", "question": "Why BUY?"},
        )
        assert dec_res.status_code == 200
        dec_body = dec_res.json()
        assert dec_body["source"] == "deterministic_fallback"
        assert dec_body["model"] is None
        assert len(dec_body["bullets"]) >= 3
        assert "BUY" in dec_body["summary"]

        bt_res = client.post(
            "/api/ai/analyze",
            json={"ticker": "AAPL", "mode": "backtest", "dataset": "UNSEEN_FINAL_TEST"},
        )
        assert bt_res.status_code == 200
        bt_body = bt_res.json()
        assert bt_body["source"] == "deterministic_fallback"
        assert bt_body["model"] is None
        assert "UNSEEN_FINAL_TEST" in bt_body["summary"]
        assert "-$376.95" in bt_body["summary"]
        assert "$-" not in bt_body["summary"]


def test_ai_analyze_live_gemini_and_error_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_analyst, "load_repo_env", lambda *args, **kwargs: None)
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key-not-logged")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")

    captured_headers: dict[str, str] = {}

    def _mock_post_ok(url: str, headers: dict[str, str], json: dict, timeout: float):  # noqa: A002
        captured_headers.update(headers)
        assert "test-secret-key-not-logged" not in url
        payload = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"summary": "BUY triggered on 2025-10-14 with score +0.343.", "bullets": ["Trend led with +0.289.", "Volatility 1.95% cleared 3.50% gate.", "Sizing is 10 shares."]}'
                            }
                        ]
                    }
                }
            ]
        }
        return SimpleNamespace(status_code=200, json=lambda: payload)

    monkeypatch.setattr(ai_analyst.httpx, "post", _mock_post_ok)
    with TestClient(api.app) as client:
        ok_res = client.post(
            "/api/ai/analyze",
            json={"ticker": "AAPL", "mode": "decision", "date": "2025-10-14"},
        )
        assert ok_res.status_code == 200
        ok_body = ok_res.json()
        assert ok_body["source"] == "gemini_live"
        assert ok_body["model"] == "gemini-2.5-flash"
        assert len(ok_body["bullets"]) == 3
        assert captured_headers.get("x-goog-api-key") == "test-secret-key-not-logged"

        # HTTP error -> graceful fallback (HTTP 200, never leaks key)
        monkeypatch.setattr(
            ai_analyst.httpx,
            "post",
            lambda *args, **kwargs: SimpleNamespace(status_code=503, json=lambda: {}),
        )
        err_res = client.post(
            "/api/ai/analyze",
            json={"ticker": "AAPL", "mode": "backtest", "dataset": "VALIDATION"},
        )
        assert err_res.status_code == 200
        assert err_res.json()["source"] == "deterministic_fallback"
        assert "test-secret-key-not-logged" not in json.dumps(err_res.json())

        # Timeout -> graceful fallback
        def _raise_timeout(*args, **kwargs):
            raise httpx.ReadTimeout("timed out")

        monkeypatch.setattr(ai_analyst.httpx, "post", _raise_timeout)
        to_res = client.post(
            "/api/ai/analyze",
            json={"ticker": "AAPL", "mode": "decision", "date": "2025-04-04"},
        )
        assert to_res.status_code == 200
        assert to_res.json()["source"] == "deterministic_fallback"


def test_ai_analyze_input_validation() -> None:
    with TestClient(api.app) as client:
        assert client.post("/api/ai/analyze", json={"ticker": "MSFT", "mode": "decision", "date": "2025-10-14"}).status_code == 422
        assert client.post("/api/ai/analyze", json={"ticker": "AAPL", "mode": "decision"}).status_code == 422
        assert client.post("/api/ai/analyze", json={"ticker": "AAPL", "mode": "decision", "date": "2099-01-01"}).status_code == 404
        assert client.post("/api/ai/analyze", json={"ticker": "AAPL", "mode": "backtest", "dataset": "DEV"}).status_code == 422
        assert (
            client.post(
                "/api/ai/analyze",
                json={"ticker": "AAPL", "mode": "decision", "date": "2025-10-14", "question": "x" * 241},
            ).status_code
            == 422
        )
