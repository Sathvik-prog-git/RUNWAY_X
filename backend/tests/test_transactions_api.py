import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from conftest import ORIGIN, register_and_login  # noqa: E402
from main import create_app  # noqa: E402

VALID = {
    "transactionId": "INV-1",
    "party": "Shree Auto",
    "type": "Incoming",
    "amount": 1500.5,
    "invoiceDate": "2026-09-01",
    "dueDate": "2026-10-01",
    "paymentDate": None,
    "status": None,
}


@pytest.fixture
def authed_client(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        headers = register_and_login(c)
        c.headers.update(headers)
        yield c


def test_health_and_readiness(authed_client):
    r = authed_client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    rr = authed_client.get("/api/health/ready")
    assert rr.status_code == 200 and rr.json()["database"] == "sqlite"
    assert r.headers.get("x-request-id")


def test_transactions_require_authentication(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as anon:
        anon.headers["Origin"] = ORIGIN
        assert anon.get("/api/transactions").status_code == 401
        assert anon.post("/api/transactions", json=VALID).status_code == 401


def test_create_list_and_derived_status(authed_client):
    r = authed_client.post("/api/transactions", json=VALID)
    assert r.status_code == 201
    assert r.json()["status"] == "Overdue"  # due date is in the past
    assert [t["transactionId"] for t in authed_client.get("/api/transactions").json()] == ["INV-1"]


def test_duplicate_id_rejected_on_create(authed_client):
    authed_client.post("/api/transactions", json=VALID)
    assert authed_client.post("/api/transactions", json=VALID).status_code == 409


def test_update_and_delete(authed_client):
    authed_client.post("/api/transactions", json=VALID)
    paid = {**VALID, "paymentDate": "2026-09-30", "status": "Paid"}
    r = authed_client.put("/api/transactions/INV-1", json=paid)
    assert r.status_code == 200 and r.json()["status"] == "Paid"
    assert authed_client.delete("/api/transactions/INV-1").status_code == 204
    assert authed_client.get("/api/transactions").json() == []
    assert authed_client.delete("/api/transactions/INV-1").status_code == 404


def test_import_skips_existing_and_in_file_duplicates(authed_client):
    authed_client.post("/api/transactions", json=VALID)
    body = {"transactions": [VALID, {**VALID, "transactionId": "INV-2"}, {**VALID, "transactionId": "INV-2"}]}
    r = authed_client.post("/api/transactions/import", json=body)
    assert r.status_code == 200
    assert r.json() == {"imported": 1, "skipped": 2}


def test_server_side_filtering_and_pagination(authed_client):
    items = [
        {**VALID, "transactionId": f"INV-{i:02d}", "party": "Alpha" if i % 2 == 0 else "Beta"}
        for i in range(1, 6)
    ]
    authed_client.post("/api/transactions/import", json={"transactions": items})
    page = authed_client.get("/api/transactions/paged?search=Alpha&page=1&page_size=1").json()
    assert page["total"] == 2 and page["totalPages"] == 2 and len(page["items"]) == 1


def test_validation_errors_are_structured(authed_client):
    bad = {**VALID, "amount": -5}
    r = authed_client.post("/api/transactions", json=bad)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)
    assert any("amount" in str(item.get("loc")) for item in r.json()["detail"])


def test_due_before_invoice_rejected(authed_client):
    r = authed_client.post("/api/transactions", json={**VALID, "dueDate": "2026-08-01"})
    assert r.status_code == 422


def test_paid_requires_payment_date(authed_client):
    r = authed_client.post("/api/transactions", json={**VALID, "status": "Paid"})
    assert r.status_code == 422


def test_pending_cannot_have_payment_date(authed_client):
    r = authed_client.post("/api/transactions", json={**VALID, "status": "Pending", "paymentDate": "2026-09-30"})
    assert r.status_code == 422
