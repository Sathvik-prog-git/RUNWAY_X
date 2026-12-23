"""Multi-tenant Orders CRUD router (Sales Orders & Purchase Orders)."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

import repository
from config import Settings
from db import connection, ensure_app_tables
from deps import get_settings, require_tenant_read, require_tenant_write
from schemas import Order, OrderIn

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _row_to_order(row: sqlite3.Row) -> dict:
    return {
        "orderId": row["order_id"],
        "counterparty": row["counterparty"],
        "orderType": row["order_type"],
        "item": row["item"],
        "quantity": round(float(row["quantity"]), 2),
        "unitPrice": round(float(row["unit_price"]), 2),
        "totalAmount": round(float(row["total_amount"]), 2),
        "orderDate": row["order_date"],
        "expectedDelivery": row["expected_delivery"],
        "status": row["status"],
        "notes": row["notes"] or "",
    }


@router.get("", response_model=list[Order])
def list_orders(
    order_type: str | None = Query(None, alias="type"),
    status: str | None = Query(None),
    search: str | None = Query(None, max_length=120),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        clauses = ["company_id = ?"]
        args: list = [company_id]
        if order_type in ("Sales Order", "Purchase Order"):
            clauses.append("order_type = ?")
            args.append(order_type)
        if status:
            clauses.append("status = ?")
            args.append(status)
        if search and search.strip():
            p = f"%{search.strip()}%"
            clauses.append("(order_id LIKE ? OR counterparty LIKE ? OR item LIKE ?)")
            args.extend([p, p, p])
        rows = conn.execute(
            f"SELECT * FROM orders WHERE {' AND '.join(clauses)} ORDER BY order_date DESC, order_id",
            args,
        ).fetchall()
        return [_row_to_order(r) for r in rows]


@router.post("", response_model=Order, status_code=201)
def create_order(
    body: OrderIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    total = round(body.quantity * body.unitPrice, 2)
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        if conn.execute(
            "SELECT 1 FROM orders WHERE company_id = ? AND order_id = ?", (company_id, body.orderId)
        ).fetchone():
            raise HTTPException(status_code=409, detail=f'order_id "{body.orderId}" already exists')
        conn.execute(
            "INSERT INTO orders "
            "(company_id, order_id, counterparty, order_type, item, quantity, unit_price, total_amount, "
            " order_date, expected_delivery, status, notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                company_id, body.orderId, body.counterparty, body.orderType, body.item,
                body.quantity, body.unitPrice, total, body.orderDate.isoformat(),
                body.expectedDelivery.isoformat(), body.status, body.notes.strip(),
            ),
        )
        repository.record_audit(
            conn, company_id, user["user_id"], "create", "order", body.orderId,
            {"orderType": body.orderType, "totalAmount": total},
        )
        row = conn.execute(
            "SELECT * FROM orders WHERE company_id = ? AND order_id = ?", (company_id, body.orderId)
        ).fetchone()
        return _row_to_order(row)


@router.put("/{order_id}", response_model=Order)
def update_order(
    order_id: str,
    body: OrderIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    total = round(body.quantity * body.unitPrice, 2)
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        if body.orderId != order_id and conn.execute(
            "SELECT 1 FROM orders WHERE company_id = ? AND order_id = ?", (company_id, body.orderId)
        ).fetchone():
            raise HTTPException(status_code=409, detail=f'order_id "{body.orderId}" already exists')
        cur = conn.execute(
            "UPDATE orders SET order_id=?, counterparty=?, order_type=?, item=?, quantity=?, unit_price=?, "
            "total_amount=?, order_date=?, expected_delivery=?, status=?, notes=?, updated_at=datetime('now') "
            "WHERE company_id=? AND order_id=?",
            (
                body.orderId, body.counterparty, body.orderType, body.item,
                body.quantity, body.unitPrice, total, body.orderDate.isoformat(),
                body.expectedDelivery.isoformat(), body.status, body.notes.strip(),
                company_id, order_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        repository.record_audit(
            conn, company_id, user["user_id"], "update", "order", body.orderId,
            {"previousId": order_id, "status": body.status},
        )
        row = conn.execute(
            "SELECT * FROM orders WHERE company_id = ? AND order_id = ?", (company_id, body.orderId)
        ).fetchone()
        return _row_to_order(row)


@router.delete("/{order_id}", status_code=204)
def delete_order(
    order_id: str,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        cur = conn.execute("DELETE FROM orders WHERE company_id = ? AND order_id = ?", (company_id, order_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        repository.record_audit(conn, company_id, user["user_id"], "delete", "order", order_id)
