"""Multi-tenant Manufacturing production runs CRUD router (PG + SQLite)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

import db_core
from config import Settings
from deps import get_settings, require_tenant_read, require_tenant_write
from models import metadata
from schemas import ManufacturingRun, ManufacturingRunIn

router = APIRouter(prefix="/api/manufacturing", tags=["manufacturing"])


def _ensure_tables(settings: Settings) -> None:
    if not settings.is_postgres:
        metadata.create_all(db_core.get_engine(settings))


@router.get("/runs", response_model=list[ManufacturingRun])
def list_runs(
    status: str | None = Query(None),
    search: str | None = Query(None, max_length=120),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        return db_core.list_runs(conn, company_id, status=status, search=search)


@router.post("/runs", response_model=ManufacturingRun, status_code=201)
def create_run(
    body: ManufacturingRunIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        if db_core.run_exists(conn, company_id, body.runId):
            raise HTTPException(status_code=409, detail=f'run_id "{body.runId}" already exists')
        created = db_core.create_run(conn, company_id, body)
        db_core.record_audit(
            conn, company_id, int(user["user_id"]), "create", "manufacturing_run", body.runId,
            {"totalCost": created["totalCost"], "status": body.status},
        )
        return created


@router.put("/runs/{run_id}", response_model=ManufacturingRun)
def update_run(
    run_id: str,
    body: ManufacturingRunIn,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        if body.runId != run_id and db_core.run_exists(conn, company_id, body.runId):
            raise HTTPException(status_code=409, detail=f'run_id "{body.runId}" already exists')
        updated = db_core.update_run(conn, company_id, run_id, body)
        if updated is None:
            raise HTTPException(status_code=404, detail="Manufacturing run not found")
        db_core.record_audit(
            conn, company_id, int(user["user_id"]), "update", "manufacturing_run", body.runId,
            {"previousId": run_id, "status": body.status},
        )
        return updated


@router.delete("/runs/{run_id}", status_code=204)
def delete_run(
    run_id: str,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        if not db_core.delete_run(conn, company_id, run_id):
            raise HTTPException(status_code=404, detail="Manufacturing run not found")
        db_core.record_audit(conn, company_id, int(user["user_id"]), "delete", "manufacturing_run", run_id)
