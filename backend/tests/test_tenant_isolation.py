"""Security tests verifying strict company_id isolation and CSRF enforcement."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from conftest import ORIGIN, register_and_login  # noqa: E402
from db import connection  # noqa: E402
from main import create_app  # noqa: E402

TX = {
    "transactionId": "INV-SHARED-001",
    "party": "Common Supplier",
    "type": "Incoming",
    "amount": 50000,
    "invoiceDate": "2026-11-01",
    "dueDate": "2026-12-01",
    "paymentDate": None,
    "status": None,
}


def test_companies_are_strictly_isolated(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c1, TestClient(app, base_url=ORIGIN) as c2:
        c1.headers["Origin"] = ORIGIN
        c2.headers["Origin"] = ORIGIN
        h1 = register_and_login(c1, email="a@company1.com", company="Company One")
        h2 = register_and_login(c2, email="b@company2.com", company="Company Two")

        # Both companies can create INV-SHARED-001 independently.
        assert c1.post("/api/transactions", json=TX, headers=h1).status_code == 201
        assert c2.post("/api/transactions", json={**TX, "amount": 99000}, headers=h2).status_code == 201

        assert c1.get("/api/transactions").json()[0]["amount"] == 50000
        assert c2.get("/api/transactions").json()[0]["amount"] == 99000

        # Opening balances are isolated.
        assert c1.put("/api/opening-balance", json={"amount": 100000}, headers=h1).status_code == 200
        assert c2.get("/api/opening-balance").json() == {"amount": None, "isSet": False}

        # Deleting from company 1 does not affect company 2.
        assert c1.delete("/api/transactions/INV-SHARED-001", headers=h1).status_code == 204
        assert c1.get("/api/transactions").json() == []
        assert len(c2.get("/api/transactions").json()) == 1

        # Audit events recorded.
        with connection(settings.database_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]
        assert count >= 4


def test_mutations_require_csrf_token(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        register_and_login(c, email="csrf@company.com", company="CSRF Corp")
        # No X-CSRF-Token header -> 403
        assert c.post("/api/transactions", json=TX).status_code == 403
        assert c.put("/api/opening-balance", json={"amount": 1000}).status_code == 403
