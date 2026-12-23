"""Proactive AI suggestions & persistent interactive financial chat copilot (PG + SQLite)."""
from __future__ import annotations

import time
from datetime import date

from fastapi import APIRouter, Depends

import ai_assistant
import db_core
from config import Settings
from deps import get_settings, require_tenant_read, require_tenant_write
from models import metadata
from schemas import AiChatRequest

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _ensure_tables(settings: Settings) -> None:
    if not settings.is_postgres:
        metadata.create_all(db_core.get_engine(settings))


def _load_full_context(conn, company_id: int):
    txs = db_core.list_transactions(conn, company_id)
    opening = db_core.get_opening_balance(conn, company_id)
    orders = db_core.list_orders(conn, company_id)
    runs = db_core.list_runs(conn, company_id)
    return txs, opening, orders, runs


@router.get("/suggestions")
def get_suggestions(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        txs, opening, orders, runs = _load_full_context(conn, company_id)
    return {
        "asOf": date.today().isoformat(),
        "mode": "data_copilot",
        "suggestions": ai_assistant.generate_suggestions(txs, opening, orders, runs, date.today()),
    }


@router.get("/chat/history")
def get_chat_history(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        return {"messages": db_core.list_chat_messages(conn, company_id)}


@router.post("/chat")
def send_chat_message(
    body: AiChatRequest,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    _ensure_tables(settings)
    now = int(time.time())
    with db_core.db_session(settings) as conn:
        txs, opening, orders, runs = _load_full_context(conn, company_id)
        db_core.append_chat_message(conn, company_id, int(user["user_id"]), "user", body.message, now)
        result = ai_assistant.answer_question(body.message, txs, opening, orders, runs, date.today())
        msg_id = db_core.append_chat_message(conn, company_id, int(user["user_id"]), "assistant", result["reply"], now)
        return {
            "id": msg_id,
            "role": "assistant",
            "content": result["reply"],
            "mode": result["mode"],
            "sources": result["sources"],
            "createdAt": now,
        }


@router.delete("/chat/history", status_code=204)
def clear_chat_history(
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    _ensure_tables(settings)
    with db_core.db_session(settings) as conn:
        db_core.clear_chat_messages(conn, company_id)
