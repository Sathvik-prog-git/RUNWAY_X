"""RUNWAY X API entrypoint (Stages 1-2: transactions CRUD + CSV import on SQLite; forecast, risks, simulate, recommendations).

Run locally from this folder:  uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

import os
from datetime import date

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import repository
from db import get_conn
from schemas import (
    ImportRequest, ImportResult, OpeningBalance, OpeningBalanceIn, SimulateRequest, Transaction, TransactionIn,
)
import interventions as interventions_engine
import risk
import simulation

app = FastAPI(title="RUNWAY X API", version="0.3.0")

# Comma-separated list, e.g. "https://runway-x.vercel.app,http://localhost:5173"
_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    # Frontend api clients read `detail` as a string, so flatten Pydantic errors into one message.
    messages = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"] if p not in ("body", "transactions"))
        messages.append(f"{loc or 'request'}: {err['msg']}")
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages)})


@app.get("/api/health")
def health():
    get_conn().execute("SELECT 1")
    return {"status": "ok", "database": "sqlite"}


@app.get("/api/transactions", response_model=list[Transaction])
def list_transactions():
    return repository.list_transactions()


@app.post("/api/transactions", response_model=Transaction, status_code=201)
def create_transaction(body: TransactionIn):
    if repository.exists(body.transactionId):
        raise HTTPException(status_code=409, detail=f'transaction_id "{body.transactionId}" already exists')
    repository.insert(body, date.today())
    return next(t for t in repository.list_transactions() if t.transactionId == body.transactionId)


@app.put("/api/transactions/{transaction_id}", response_model=Transaction)
def update_transaction(transaction_id: str, body: TransactionIn):
    if body.transactionId != transaction_id and repository.exists(body.transactionId):
        raise HTTPException(status_code=409, detail=f'transaction_id "{body.transactionId}" already exists')
    if not repository.exists(transaction_id):
        raise HTTPException(status_code=404, detail="Transaction not found")
    repository.replace(transaction_id, body, date.today())
    return next(t for t in repository.list_transactions() if t.transactionId == body.transactionId)


@app.delete("/api/transactions/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: str):
    if not repository.delete(transaction_id):
        raise HTTPException(status_code=404, detail="Transaction not found")


@app.post("/api/transactions/import", response_model=ImportResult)
def import_transactions(body: ImportRequest):
    today = date.today()
    # Rows whose transaction_id already exists are skipped (same rule as the frontend).
    # Duplicates within the same upload: keep the first occurrence only.
    seen: set[str] = set()
    fresh: list[TransactionIn] = []
    skipped = 0
    for tx in body.transactions:
        if tx.transactionId in seen or repository.exists(tx.transactionId):
            skipped += 1
            continue
        seen.add(tx.transactionId)
        fresh.append(tx)
    for tx in fresh:
        repository.insert(tx, today)
    return ImportResult(imported=len(fresh), skipped=skipped)


# ── Opening balance ────────────────────────────────────────────────────────────

@app.get("/api/opening-balance", response_model=OpeningBalance)
def get_opening_balance():
    amount = repository.get_opening_balance()
    return OpeningBalance(amount=amount, isSet=amount is not None)


@app.put("/api/opening-balance", response_model=OpeningBalance)
def put_opening_balance(body: OpeningBalanceIn):
    repository.set_opening_balance(body.amount)
    return OpeningBalance(amount=round(body.amount, 2), isSet=True)


def _opening_or_zero() -> float:
    # Without an opening balance the forecast is still computed (from 0) and the response says so.
    return repository.get_opening_balance() or 0.0


# ── Predict / Identify / Act ─────────────────────────────────────────────────

@app.get("/api/forecast")
def get_forecast(days: int = Query(30, ge=1, le=365)):
    amount = repository.get_opening_balance()
    result = simulation.forecast(repository.list_transactions(), amount or 0.0, days, date.today())
    result["opening_balance_set"] = amount is not None
    return result


@app.get("/api/risks")
def get_risks(days: int = Query(30, ge=1, le=365)):
    return risk.analyze(repository.list_transactions(), _opening_or_zero(), days, date.today())


@app.post("/api/simulate")
def post_simulate(body: SimulateRequest):
    try:
        return simulation.simulate(
            repository.list_transactions(), _opening_or_zero(), body.days, body.interventions, date.today()
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/recommendations")
def get_recommendations(days: int = Query(30, ge=1, le=365)):
    return interventions_engine.recommend(repository.list_transactions(), _opening_or_zero(), days, date.today())
