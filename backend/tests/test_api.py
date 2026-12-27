"""Tests for read-only FastAPI endpoints, schema contracts, and security allowlists."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import api  # noqa: E402


def test_health_and_strategy_endpoints() -> None:
    with TestClient(api.app) as client:
        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        health = health_res.json()
        assert health["status"] == "ok"
        assert health["ticker"] == "AAPL"
        assert health["available_dates_count"] >= 500
        assert len(health["config_hash"]) == 64

        strat_res = client.get("/api/strategy?ticker=aapl")
        assert strat_res.status_code == 200
        strat = strat_res.json()
        assert strat["ticker"] == "AAPL"
        assert len(strat["factor_definitions"]) == 5
        assert len(strat["limitations"]) >= 4
        assert len(strat["ai_log"]) == 4


def test_dashboard_default_and_specific_date() -> None:
    with TestClient(api.app) as client:
        default_res = client.get("/api/dashboard?ticker=AAPL")
        assert default_res.status_code == 200
        default_data = default_res.json()
        assert default_data["selected_date"] == "2026-12-24"
        assert default_data["simulation_mode"] is True
        assert len(default_data["recent_decisions"]) == 10
        assert len(default_data["price_series"]) == api.CHART_WINDOW_DAYS
        assert default_data["available_dates"][-1] == "2026-12-24"

        dated_res = client.get("/api/dashboard?ticker=AAPL&date=2025-10-14")
        assert dated_res.status_code == 200
        dated_data = dated_res.json()
        assert dated_data["selected_date"] == "2025-10-14"
        assert dated_data["split_label"] == "VALIDATION"
        assert dated_data["decision_snapshot"]["date"] == "2025-10-14"


def test_backtest_validation_and_frozen_unseen() -> None:
    with TestClient(api.app) as client:
        val_res = client.get("/api/backtest?ticker=AAPL&dataset=VALIDATION")
        assert val_res.status_code == 200
        val = val_res.json()
        assert val["is_frozen_unseen"] is False
        assert len(val["ablation_validation"]) == 3
        assert len(val["equity_curve"]) > 0

        unseen_res = client.get("/api/backtest?ticker=AAPL&dataset=UNSEEN_FINAL_TEST")
        assert unseen_res.status_code == 200
        unseen = unseen_res.json()
        assert unseen["is_frozen_unseen"] is True
        assert unseen["ablation_validation"] is None
        assert unseen["config_hash"] == val["config_hash"]


def test_security_allowlists_and_error_responses() -> None:
    with TestClient(api.app) as client:
        assert client.get("/api/dashboard?ticker=MSFT").status_code == 400
        assert client.get("/api/dashboard?ticker=../../etc/passwd").status_code == 400
        assert client.get("/api/dashboard?ticker=AAPL&date=not-a-date").status_code == 400
        assert client.get("/api/dashboard?ticker=AAPL&date=2099-01-01").status_code == 404
        assert client.get("/api/backtest?ticker=AAPL&dataset=DEV").status_code == 422
        assert client.get("/api/strategy?ticker=NVDA").status_code == 400


def test_cors_allowlist_and_global_500_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    with TestClient(api.app) as client:
        ok_cors = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
        assert ok_cors.headers.get("access-control-allow-origin") == "http://localhost:3000"

        bad_cors = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
        assert "access-control-allow-origin" not in bad_cors.headers

    def _boom():
        raise RuntimeError("sensitive internal detail")

    with TestClient(api.app, raise_server_exceptions=False) as err_client:
        monkeypatch.setattr(api, "_get_store", _boom)
        res = err_client.get("/api/health")
        assert res.status_code == 500
        assert res.json() == {"detail": "Internal server error"}
