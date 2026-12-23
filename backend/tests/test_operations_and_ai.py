"""Tests for Orders CRUD, Manufacturing runs CRUD, AI suggestions, and persistent AI chat."""
from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from conftest import ORIGIN, register_and_login  # noqa: E402
from main import create_app  # noqa: E402


def _iso(days):
    return (date.today() + timedelta(days=days)).isoformat()


def test_orders_crud_and_tenant_isolation(settings):
    app = create_app(settings)
    order = {
        "orderId": "SO-101",
        "counterparty": "Orion Hydraulics",
        "orderType": "Sales Order",
        "item": "CNC Flange",
        "quantity": 10,
        "unitPrice": 2500,
        "orderDate": _iso(-5),
        "expectedDelivery": _iso(10),
        "status": "Confirmed",
        "notes": "Priority batch",
    }
    with TestClient(app, base_url=ORIGIN) as c1, TestClient(app, base_url=ORIGIN) as c2:
        c1.headers["Origin"] = ORIGIN
        c2.headers["Origin"] = ORIGIN
        c1.headers.update(register_and_login(c1, email="o1@co.com", company="Co One"))
        c2.headers.update(register_and_login(c2, email="o2@co.com", company="Co Two"))

        created = c1.post("/api/orders", json=order)
        assert created.status_code == 201
        assert created.json()["totalAmount"] == 25000.0
        assert c2.get("/api/orders").json() == []

        updated = c1.put("/api/orders/SO-101", json={**order, "status": "In Production"})
        assert updated.status_code == 200 and updated.json()["status"] == "In Production"
        assert c1.delete("/api/orders/SO-101").status_code == 204
        assert c1.get("/api/orders").json() == []


def test_manufacturing_runs_crud(settings):
    app = create_app(settings)
    run = {
        "runId": "MFG-101",
        "productName": "Valve Housing",
        "orderRef": "SO-101",
        "machineLine": "Line A",
        "batchSize": 100,
        "completedQty": 40,
        "unitCost": 350,
        "startDate": _iso(-3),
        "targetDate": _iso(7),
        "status": "In Progress",
    }
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        c.headers.update(register_and_login(c, email="mfg@co.com", company="Mfg Co"))

        r = c.post("/api/manufacturing/runs", json=run)
        assert r.status_code == 201
        assert r.json()["totalCost"] == 35000.0
        assert r.json()["progressPct"] == 40.0

        bad = c.post("/api/manufacturing/runs", json={**run, "runId": "MFG-BAD", "completedQty": 150})
        assert bad.status_code == 422

        u = c.put("/api/manufacturing/runs/MFG-101", json={**run, "completedQty": 100, "status": "Completed"})
        assert u.status_code == 200 and u.json()["progressPct"] == 100.0
        assert c.delete("/api/manufacturing/runs/MFG-101").status_code == 204


def test_ai_suggestions_and_chat_persistence(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        c.headers.update(register_and_login(c, email="ai@co.com", company="AI Co"))

        # Empty workspace still yields helpful onboarding suggestions
        sg0 = c.get("/api/ai/suggestions")
        assert sg0.status_code == 200 and len(sg0.json()["suggestions"]) >= 1

        # Add real opening balance, overdue receivable, delayed run, and order
        c.put("/api/opening-balance", json={"amount": 50000})
        c.post(
            "/api/transactions",
            json={
                "transactionId": "INV-LATE-1",
                "party": "Slow Buyer Co",
                "type": "Incoming",
                "amount": 120000,
                "invoiceDate": _iso(-40),
                "dueDate": _iso(-10),
                "paymentDate": None,
                "status": None,
            },
        )
        c.post(
            "/api/orders",
            json={
                "orderId": "SO-9",
                "counterparty": "Slow Buyer Co",
                "orderType": "Sales Order",
                "item": "Gear Box",
                "quantity": 5,
                "unitPrice": 10000,
                "orderDate": _iso(-5),
                "expectedDelivery": _iso(5),
                "status": "Confirmed",
            },
        )
        c.post(
            "/api/manufacturing/runs",
            json={
                "runId": "MFG-9",
                "productName": "Gear Box",
                "orderRef": "SO-9",
                "machineLine": "Line B",
                "batchSize": 50,
                "completedQty": 10,
                "unitCost": 400,
                "startDate": _iso(-10),
                "targetDate": _iso(-1),
                "status": "Delayed",
            },
        )

        sg1 = c.get("/api/ai/suggestions").json()["suggestions"]
        categories = {s["category"] for s in sg1}
        assert "Receivables" in categories
        assert "Manufacturing" in categories

        # Chat Q&A grounded in live DB + persisted history
        reply = c.post("/api/ai/chat", json={"message": "Which invoices are overdue?"})
        assert reply.status_code == 200
        assert "INV-LATE-1" in reply.json()["content"]

        reply2 = c.post("/api/ai/chat", json={"message": "Summarize manufacturing runs"})
        assert reply2.status_code == 200 and "10 / 50" in reply2.json()["content"]

        hist = c.get("/api/ai/chat/history").json()["messages"]
        assert len(hist) == 4  # 2 user + 2 assistant messages

        assert c.delete("/api/ai/chat/history").status_code == 204
        assert c.get("/api/ai/chat/history").json()["messages"] == []
