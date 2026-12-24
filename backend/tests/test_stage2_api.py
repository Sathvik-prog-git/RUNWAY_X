from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from conftest import ORIGIN, register_and_login  # noqa: E402
from main import create_app  # noqa: E402


def _iso(days):
    return (date.today() + timedelta(days=days)).isoformat()


def tx(tid, type_, amount, due_days, party=None):
    return {
        "transactionId": tid,
        "party": party or tid,
        "type": type_,
        "amount": amount,
        "invoiceDate": _iso(-30),
        "dueDate": _iso(due_days),
        "paymentDate": None,
        "status": None,
    }


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app, base_url=ORIGIN) as c:
        c.headers["Origin"] = ORIGIN
        c.headers.update(register_and_login(c))
        yield c


@pytest.fixture
def loaded(client):
    client.post(
        "/api/transactions/import",
        json={
            "transactions": [
                tx("IN1", "Incoming", 1000, 20, "Acme"),
                tx("OUT1", "Outgoing", 1500, 5, "Steel Co"),
            ]
        },
    )
    return client


def test_opening_balance_roundtrip(client):
    assert client.get("/api/opening-balance").json() == {"amount": None, "isSet": False}
    assert client.put("/api/opening-balance", json={"amount": 250000}).json()["isSet"] is True
    assert client.get("/api/opening-balance").json()["amount"] == 250000


def test_forecast_endpoint_shape_and_flags(loaded):
    loaded.put("/api/opening-balance", json={"amount": 100})
    r = loaded.get("/api/forecast?days=14").json()
    assert r["days"] == 14 and len(r["daily"]) == 14
    assert r["opening_balance_set"] is True
    assert r["summary"]["earliest_negative_date"] is not None
    assert r["assumptions"]


def test_forecast_rejects_bad_days(client):
    assert client.get("/api/forecast?days=0").status_code == 422
    assert client.get("/api/forecast?days=400").status_code == 422


def test_risks_endpoint(loaded):
    loaded.put("/api/opening-balance", json={"amount": 100})
    r = loaded.get("/api/risks?days=30").json()
    assert any(x["transactionId"] == "OUT1" for x in r["contributingPayments"])


def test_simulate_endpoint_and_bad_input(loaded):
    loaded.put("/api/opening-balance", json={"amount": 100})
    body = {"days": 30, "interventions": [{"kind": "delay_supplier", "transactionId": "OUT1", "days": 30}]}
    r = loaded.post("/api/simulate", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["after"]["shortage_days"] <= data["before"]["shortage_days"]
    assert isinstance(data["before_daily"][0]["date"], str)
    bad = {"interventions": [{"kind": "partial_payment", "transactionId": "IN1", "days": 3}]}
    assert loaded.post("/api/simulate", json=bad).status_code == 422
    wrong = {"interventions": [{"kind": "collect_earlier", "transactionId": "OUT1", "days": 3}]}
    assert loaded.post("/api/simulate", json=wrong).status_code == 422


def test_recommendations_endpoint(loaded):
    loaded.put("/api/opening-balance", json={"amount": 100})
    r = loaded.get("/api/recommendations?days=30").json()
    assert "recommendations" in r and "baseline" in r


def test_forecast_without_opening_balance_says_so(loaded):
    r = loaded.get("/api/forecast?days=14").json()
    assert r["opening_balance_set"] is False
