"""Multi-tenant Orders CRUD router (Sales Orders & Purchase Orders, PG + SQLite)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

import db_core
from config import Settings
from deps import get_settings, require_tenant_read, require_tenant_write
from models import metadata
from schemas import Order, OrderIn

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _ensure_tables(settings: Settings) -> None:
    if not settings.is_postgres:
        metadata.create_all(db_core.get_engine(settings))


@router.get("", response_model=list[Order])
def list_orders(
    order_type: str | None = Query(None, alias="type"),
    status: str | None = Query(None),
    search: str | None = Query(None, max_length=120),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        return db_core.list_orders(conn, company_id, order_type=order_type, status=status, search=search)


@router.post("", response_model=Order, status_code=201)
def create_order(
    body: OrderIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        if db_core.order_exists(conn, company_id, body.orderId):
            raise HTTPException(status_code=409, detail=f'order_id "{body.orderId}" already exists')
        created = db_core.create_order(conn, company_id, body)
        db_core.record_audit(
            conn, company_id, int(user["user_id"]), "create", "order", body.orderId,
            {"orderType": body.orderType, "totalAmount": created["totalAmount"]},
        )
        return created


@router.put("/{order_id}", response_model=Order)
def update_order(
    order_id: str,
    body: OrderIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        if body.orderId != order_id and db_core.order_exists(conn, company_id, body.orderId):
            raise HTTPException(status_code=409, detail=f'order_id "{body.orderId}" already exists')
        updated = db_core.update_order(conn, company_id, order_id, body)
        if updated is None:
            raise HTTPException(status_code=404, detail="Order not found")
        db_core.record_audit(
            conn, company_id, int(user["user_id"]), "update", "order", body.orderId,
            {"previousId": order_id, "status": body.status},
        )
        return updated


@router.delete("/{order_id}", status_code=204)
def delete_order(
    order_id: str,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        if not db_core.delete_order(conn, company_id, order_id):
            raise HTTPException(status_code=404, detail="Order not found")
        db_core.record_audit(conn, company_id, int(user["user_id"]), "delete", "order", order_id)
