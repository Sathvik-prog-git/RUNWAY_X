"""Proactive AI suggestions & persistent interactive financial chat copilot."""
from __future__ import annotations

import time
from datetime import date

from fastapi import APIRouter, Depends

import ai_assistant
import repository
from config import Settings
from db import connection, ensure_app_tables
from deps import get_settings, require_tenant_read, require_tenant_write
from routers.manufacturing import _row_to_run
from routers.orders import _row_to_order
from schemas import AiChatRequest

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _load_full_context(conn, company_id: int):
    ensure_app_tables(conn)
    txs = repository.list_transactions(conn, company_id)
    opening = repository.get_opening_balance(conn, company_id)
    orders = [
        _row_to_order(r)
        for r in conn.execute("SELECT * FROM orders WHERE company_id = ? ORDER BY order_date DESC", (company_id,)).fetchall()
    ]
    runs = [
        _row_to_run(r)
        for r in conn.execute("SELECT * FROM manufacturing_runs WHERE company_id = ? ORDER BY target_date ASC", (company_id,)).fetchall()
    ]
    return txs, opening, orders, runs


@router.get("/suggestions")
def get_suggestions(
    tenant: tuple[dict, int] = Depends(require_tenant_read),
    settings: Settings = Depends(get_settings),
):
    _user, company_id = tenant
    with connection(settings.database_path) as conn:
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
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        rows = conn.execute(
            "SELECT id, role, content, created_at FROM ai_chat_messages WHERE company_id = ? ORDER BY id ASC LIMIT 100",
            (company_id,),
        ).fetchall()
    return {
        "messages": [
            {"id": r["id"], "role": r["role"], "content": r["content"], "createdAt": r["created_at"]}
            for r in rows
        ]
    }


@router.post("/chat")
def send_chat_message(
    body: AiChatRequest,
    tenant: tuple[dict, int] = Depends(require_tenant_write),
    settings: Settings = Depends(get_settings),
):
    user, company_id = tenant
    now = int(time.time())
    with connection(settings.database_path) as conn:
        txs, opening, orders, runs = _load_full_context(conn, company_id)
        conn.execute(
            "INSERT INTO ai_chat_messages (company_id, user_id, role, content, created_at) VALUES (?, ?, 'user', ?, ?)",
            (company_id, user["user_id"], body.message, now),
        )
        result = ai_assistant.answer_question(body.message, txs, opening, orders, runs, date.today())
        cur = conn.execute(
            "INSERT INTO ai_chat_messages (company_id, user_id, role, content, created_at) VALUES (?, ?, 'assistant', ?, ?)",
            (company_id, user["user_id"], result["reply"], now),
        )
        return {
            "id": int(cur.lastrowid),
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
    with connection(settings.database_path) as conn:
        ensure_app_tables(conn)
        conn.execute("DELETE FROM ai_chat_messages WHERE company_id = ?", (company_id,))
