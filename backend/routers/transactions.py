"""Multi-tenant transaction CRUD, CSV batch import, and opening balance routes."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

import repository
from config import Settings
from db import connection
from deps import get_settings, require_tenant_read, require_tenant_write
from schemas import (
    ImportRequest,
    ImportResult,
    OpeningBalance,
    OpeningBalanceIn,
    Transaction,
    TransactionIn,
    TransactionPage,
)

router = APIRouter(prefix="/api", tags=["transactions"])


@router.get("/transactions", response_model=list[Transaction])
def list_transactions(
    search: str | None = Query(None, max_length=120),
    type: str | None = Query(None),
    status: str | None = Query(None),
    date_from: str | None = Query(None, alias="from"),
    date_to: str | None = Query(None, alias="to"),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    with connection(settings.database_path) as conn:
        return repository.list_transactions(
            conn, company_id, search=search, tx_type=type, status=status, date_from=date_from, date_to=date_to
        )


@router.get("/transactions/paged", response_model=TransactionPage)
def list_transactions_paged(
    search: str | None = Query(None, max_length=120),
    type: str | None = Query(None),
    status: str | None = Query(None),
    date_from: str | None = Query(None, alias="from"),
    date_to: str | None = Query(None, alias="to"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    with connection(settings.database_path) as conn:
        return repository.list_transactions_paginated(
            conn,
            company_id,
            search=search,
            tx_type=type,
            status=status,
            date_from=date_from,
            date_to=date_to,
            page=page,
            page_size=page_size,
        )


@router.post("/transactions", response_model=Transaction, status_code=201)
def create_transaction(
    body: TransactionIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        if repository.exists(conn, company_id, body.transactionId):
            raise HTTPException(status_code=409, detail=f'transaction_id "{body.transactionId}" already exists')
        created = repository.insert(conn, company_id, body, date.today())
        repository.record_audit(
            conn, company_id, user["user_id"], "create", "transaction", created.transactionId,
            {"amount": created.amount, "type": created.type},
        )
        return created


@router.put("/transactions/{transaction_id}", response_model=Transaction)
def update_transaction(
    transaction_id: str,
    body: TransactionIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        if body.transactionId != transaction_id and repository.exists(conn, company_id, body.transactionId):
            raise HTTPException(status_code=409, detail=f'transaction_id "{body.transactionId}" already exists')
        updated = repository.replace(conn, company_id, transaction_id, body, date.today())
        if updated is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        repository.record_audit(
            conn, company_id, user["user_id"], "update", "transaction", updated.transactionId,
            {"previousId": transaction_id, "amount": updated.amount, "status": updated.status},
        )
        return updated


@router.delete("/transactions/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: str,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        if not repository.delete(conn, company_id, transaction_id):
            raise HTTPException(status_code=404, detail="Transaction not found")
        repository.record_audit(conn, company_id, user["user_id"], "delete", "transaction", transaction_id)


@router.post("/transactions/import", response_model=ImportResult)
def import_transactions(
    body: ImportRequest,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        imported, skipped = repository.bulk_import(conn, company_id, body.transactions, date.today())
        repository.record_audit(
            conn, company_id, user["user_id"], "import", "transaction", None,
            {"imported": imported, "skipped": skipped},
        )
        return ImportResult(imported=imported, skipped=skipped)


@router.get("/opening-balance", response_model=OpeningBalance)
def get_opening_balance(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    with connection(settings.database_path) as conn:
        amount = repository.get_opening_balance(conn, company_id)
        return OpeningBalance(amount=amount, isSet=amount is not None)


@router.put("/opening-balance", response_model=OpeningBalance)
def put_opening_balance(
    body: OpeningBalanceIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        repository.set_opening_balance(conn, company_id, body.amount)
        repository.record_audit(
            conn, company_id, user["user_id"], "set_opening_balance", "setting", "opening_balance",
            {"amount": body.amount},
        )
        return OpeningBalance(amount=round(body.amount, 2), isSet=True)
