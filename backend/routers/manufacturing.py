"""Multi-tenant Manufacturing production runs CRUD router."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

import repository
from config import Settings
from db import connection, ensure_app_tables
from deps import get_settings, require_tenant_read, require_tenant_write
from schemas import ManufacturingRun, ManufacturingRunIn

router = APIRouter(prefix="/api/manufacturing", tags=["manufacturing"])


def _row_to_run(row: sqlite3.Row) -> dict:
    batch = float(row["batch_size"])
    done = float(row["completed_qty"])
    return {
        "runId": row["run_id"],
        "productName": row["product_name"],
        "orderRef": row["order_ref"],
        "machineLine": row["machine_line"],
        "batchSize": round(batch, 2),
        "completedQty": round(done, 2),
        "unitCost": round(float(row["unit_cost"]), 2),
        "totalCost": round(float(row["total_cost"]), 2),
        "progressPct": round((done / batch) * 100, 1) if batch > 0 else 0.0,
        "startDate": row["start_date"],
        "targetDate": row["target_date"],
        "status": row["status"],
    }


@router.get("/runs", response_model=list[ManufacturingRun])
def list_runs(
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
        if status:
            clauses.append("status = ?")
            args.append(status)
        if search and search.strip():
            p = f"%{search.strip()}%"
            clauses.append("(run_id LIKE ? OR product_name LIKE ? OR machine_line LIKE ? OR COALESCE(order_ref,'') LIKE ?)")
            args.extend([p, p, p, p])
        rows = conn.execute(
            f"SELECT * FROM manufacturing_runs WHERE {' AND '.join(clauses)} ORDER BY target_date ASC, run_id",
            args,
        ).fetchall()
        return [_row_to_run(r) for r in rows]


@router.post("/runs", response_model=ManufacturingRun, status_code=201)
def create_run(
    body: ManufacturingRunIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    total_cost = round(body.batchSize * body.unitCost, 2)
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        if conn.execute(
            "SELECT 1 FROM manufacturing_runs WHERE company_id = ? AND run_id = ?", (company_id, body.runId)
        ).fetchone():
            raise HTTPException(status_code=409, detail=f'run_id "{body.runId}" already exists')
        conn.execute(
            "INSERT INTO manufacturing_runs "
            "(company_id, run_id, product_name, order_ref, machine_line, batch_size, completed_qty, "
            " unit_cost, total_cost, start_date, target_date, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                company_id, body.runId, body.productName, (body.orderRef or "").strip() or None,
                body.machineLine, body.batchSize, body.completedQty, body.unitCost, total_cost,
                body.startDate.isoformat(), body.targetDate.isoformat(), body.status,
            ),
        )
        repository.record_audit(
            conn, company_id, user["user_id"], "create", "manufacturing_run", body.runId,
            {"totalCost": total_cost, "status": body.status},
        )
        row = conn.execute(
            "SELECT * FROM manufacturing_runs WHERE company_id = ? AND run_id = ?", (company_id, body.runId)
        ).fetchone()
        return _row_to_run(row)


@router.put("/runs/{run_id}", response_model=ManufacturingRun)
def update_run(
    run_id: str,
    body: ManufacturingRunIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    total_cost = round(body.batchSize * body.unitCost, 2)
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        if body.runId != run_id and conn.execute(
            "SELECT 1 FROM manufacturing_runs WHERE company_id = ? AND run_id = ?", (company_id, body.runId)
        ).fetchone():
            raise HTTPException(status_code=409, detail=f'run_id "{body.runId}" already exists')
        cur = conn.execute(
            "UPDATE manufacturing_runs SET run_id=?, product_name=?, order_ref=?, machine_line=?, "
            "batch_size=?, completed_qty=?, unit_cost=?, total_cost=?, start_date=?, target_date=?, "
            "status=?, updated_at=datetime('now') WHERE company_id=? AND run_id=?",
            (
                body.runId, body.productName, (body.orderRef or "").strip() or None,
                body.machineLine, body.batchSize, body.completedQty, body.unitCost, total_cost,
                body.startDate.isoformat(), body.targetDate.isoformat(), body.status,
                company_id, run_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Manufacturing run not found")
        repository.record_audit(
            conn, company_id, user["user_id"], "update", "manufacturing_run", body.runId,
            {"previousId": run_id, "status": body.status},
        )
        row = conn.execute(
            "SELECT * FROM manufacturing_runs WHERE company_id = ? AND run_id = ?", (company_id, body.runId)
        ).fetchone()
        return _row_to_run(row)


@router.delete("/runs/{run_id}", status_code=204)
def delete_run(
    run_id: str,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        cur = conn.execute(
            "DELETE FROM manufacturing_runs WHERE company_id = ? AND run_id = ?", (company_id, run_id)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Manufacturing run not found")
        repository.record_audit(conn, company_id, user["user_id"], "delete", "manufacturing_run", run_id)
