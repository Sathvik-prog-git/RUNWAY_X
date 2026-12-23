"""Dashboard endpoints serving real company financial metrics."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends

import dashboard_service
import repository
from config import Settings
from db import connection
from deps import get_settings, require_tenant_read

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _compute(settings: Settings, user: dict, company_id: int) -> dict:
    with connection(settings.database_path) as conn:
        txs = repository.list_transactions(conn, company_id)
        opening = repository.get_opening_balance(conn, company_id)
    name = user.get("full_name") or user.get("email", "").split("@")[0]
    return dashboard_service.build_dashboard(txs, opening, date.today(), user_name=name)


@router.get("")
def get_dashboard(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    return _compute(settings, user, company_id)


@router.get("/kpis")
def get_kpis(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    return _compute(settings, user, company_id)["kpis"]


@router.get("/cash-flow")
def get_cash_flow(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    return _compute(settings, user, company_id)["cashFlow"]


@router.get("/health-score")
def get_health_score(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    return _compute(settings, user, company_id)["healthScore"]


@router.get("/alerts")
def get_alerts(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    return _compute(settings, user, company_id)["alerts"]


@router.get("/quick-actions")
def get_quick_actions(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    return _compute(settings, user, company_id)["quickActions"]
