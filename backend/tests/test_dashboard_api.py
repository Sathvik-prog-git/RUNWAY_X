"""Tests for live /api/dashboard and /api/predictions endpoints."""
from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from conftest import ORIGIN, register_and_login  # noqa: E402
from main import create_app  # noqa: E402


def _iso(days):
    return (date.today() + timedelta(days=days)).isoformat()


def test_dashboard_reflects_live_company_data(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        c.headers.update(register_and_login(c))

        empty = c.get("/api/dashboard").json()
        assert empty["openingBalanceSet"] is False
        assert empty["healthScore"]["label"] == "No Data"

        c.put("/api/opening-balance", json={"amount": 500000})
        c.post(
            "/api/transactions/import",
            json={
                "transactions": [
                    {
                        "transactionId": "INV-1",
                        "party": "Orion",
                        "type": "Incoming",
                        "amount": 250000,
                        "invoiceDate": _iso(-15),
                        "dueDate": _iso(10),
                        "paymentDate": None,
                        "status": None,
                    },
                    {
                        "transactionId": "BILL-1",
                        "party": "Steel Co",
                        "type": "Outgoing",
                        "amount": 180000,
                        "invoiceDate": _iso(-10),
                        "dueDate": _iso(3),
                        "paymentDate": None,
                        "status": None,
                    },
                ]
            },
        )
        dash = c.get("/api/dashboard").json()
        assert dash["openingBalanceSet"] is True
        assert len(dash["kpis"]) == 4
        assert len(dash["cashFlow"]) == 6
        assert any("Due Soon" in a["title"] for a in dash["alerts"])
        assert len(dash["recentTransactions"]) == 2


def test_predictions_fallback_then_real_baseline(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        c.headers.update(register_and_login(c))

        # No paid history -> honest fallback
        pred0 = c.get("/api/predictions").json()
        assert pred0["modelAvailable"] is False
        assert pred0["modelType"] == "insufficient_data_fallback"

        # Add 3 paid incoming invoices with a 10-day delay and 1 unpaid invoice
        c.post(
            "/api/transactions/import",
            json={
                "transactions": [
                    {
                        "transactionId": f"HIST-{i}",
                        "party": "Slow Buyer",
                        "type": "Incoming",
                        "amount": 100000,
                        "invoiceDate": _iso(-90 + i * 10),
                        "dueDate": _iso(-60 + i * 10),
                        "paymentDate": _iso(-50 + i * 10),
                        "status": "Paid",
                    }
                    for i in range(3)
                ]
                + [
                    {
                        "transactionId": "OPEN-1",
                        "party": "Slow Buyer",
                        "type": "Incoming",
                        "amount": 120000,
                        "invoiceDate": _iso(-10),
                        "dueDate": _iso(10),
                        "paymentDate": None,
                        "status": None,
                    }
                ]
            },
        )
        pred1 = c.get("/api/predictions").json()
        assert pred1["modelAvailable"] is True
        assert pred1["modelType"] == "empirical_median_baseline"
        assert pred1["predictions"][0]["predictedDelayDays"] == 10
        assert pred1["predictions"][0]["lateProbability"] == 1.0
