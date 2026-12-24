"""Cash-flow forecast, risk analysis, what-if simulation, recommendations, and ML predictions (PG + SQLite)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

import db_core
import interventions as interventions_engine
import risk
import simulation
from config import Settings
from deps import get_settings, require_tenant_read, require_tenant_write
from schemas import SimulateRequest

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent
for _p in (str(_BACKEND_DIR), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ml import payment_model  # noqa: E402

router = APIRouter(prefix="/api", tags=["forecast"])


def _load_company_data(settings: Settings, company_id: int) -> tuple[list, float | None]:
    with db_core.db_session(settings) as conn:
        txs = db_core.list_transactions(conn, company_id)
        opening = db_core.get_opening_balance(conn, company_id)
        return txs, opening


@router.get("/forecast")
def get_forecast(
    days: int = Query(30, ge=1, le=365),
    use_predictions: bool = Query(False),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    txs, amount = _load_company_data(settings, company_id)
    today = date.today()
    preds_map = None
    if use_predictions:
        pred_result = payment_model.predict_receivables(txs, today)
        preds_map = pred_result["eventOverrides"] or None
    result = simulation.forecast(txs, amount or 0.0, days, today, predictions=preds_map)
    result["opening_balance_set"] = amount is not None
    result["uses_predictions"] = bool(preds_map)
    return result


@router.get("/risks")
def get_risks(
    days: int = Query(30, ge=1, le=365),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    txs, amount = _load_company_data(settings, company_id)
    return risk.analyze(txs, amount or 0.0, days, date.today())


@router.post("/simulate")
def post_simulate(
    body: SimulateRequest,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    txs, amount = _load_company_data(settings, company_id)
    today = date.today()
    preds_map = None
    if body.usePredictions:
        preds_map = payment_model.predict_receivables(txs, today)["eventOverrides"] or None
    try:
        return simulation.simulate(txs, amount or 0.0, body.days, body.interventions, today, predictions=preds_map)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/recommendations")
def get_recommendations(
    days: int = Query(30, ge=1, le=365),
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    txs, amount = _load_company_data(settings, company_id)
    return interventions_engine.recommend(txs, amount or 0.0, days, date.today())


@router.get("/predictions")
def get_predictions(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    txs, _amount = _load_company_data(settings, company_id)
    result = payment_model.predict_receivables(txs, date.today())
    return {k: v for k, v in result.items() if k != "eventOverrides"}
