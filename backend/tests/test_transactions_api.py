VALID = {
    "transactionId": "INV-1", "party": "Shree Auto", "type": "Incoming", "amount": 1500.5,
    "invoiceDate": "2026-09-01", "dueDate": "2026-10-01", "paymentDate": None, "status": None,
}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_create_list_and_derived_status(client):
    r = client.post("/api/transactions", json=VALID)
    assert r.status_code == 201
    assert r.json()["status"] == "Overdue"  # due date is in the past
    assert [t["transactionId"] for t in client.get("/api/transactions").json()] == ["INV-1"]


def test_duplicate_id_rejected_on_create(client):
    client.post("/api/transactions", json=VALID)
    assert client.post("/api/transactions", json=VALID).status_code == 409


def test_update_and_delete(client):
    client.post("/api/transactions", json=VALID)
    paid = {**VALID, "paymentDate": "2026-09-30", "status": "Paid"}
    r = client.put("/api/transactions/INV-1", json=paid)
    assert r.status_code == 200 and r.json()["status"] == "Paid"
    assert client.delete("/api/transactions/INV-1").status_code == 204
    assert client.get("/api/transactions").json() == []
    assert client.delete("/api/transactions/INV-1").status_code == 404


def test_import_skips_existing_and_in_file_duplicates(client):
    client.post("/api/transactions", json=VALID)
    body = {"transactions": [VALID, {**VALID, "transactionId": "INV-2"}, {**VALID, "transactionId": "INV-2"}]}
    r = client.post("/api/transactions/import", json=body)
    assert r.status_code == 200
    assert r.json() == {"imported": 1, "skipped": 2}


def test_validation_errors_are_string_details(client):
    bad = {**VALID, "amount": -5}
    r = client.post("/api/transactions", json=bad)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str) and "amount" in r.json()["detail"]


def test_due_before_invoice_rejected(client):
    r = client.post("/api/transactions", json={**VALID, "dueDate": "2026-08-01"})
    assert r.status_code == 422


def test_paid_requires_payment_date(client):
    r = client.post("/api/transactions", json={**VALID, "status": "Paid"})
    assert r.status_code == 422


def test_pending_cannot_have_payment_date(client):
    r = client.post("/api/transactions", json={**VALID, "status": "Pending", "paymentDate": "2026-09-30"})
    assert r.status_code == 422
