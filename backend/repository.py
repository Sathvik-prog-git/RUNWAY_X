"""Multi-tenant data access for transactions, opening balance, and audit logs.

All functions accept an explicit database connection and `company_id`, ensuring strict tenant
isolation and making migration to PostgreSQL straightforward.
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import date
from typing import Iterable

from schemas import Transaction, TransactionIn

OPENING_BALANCE_KEY = "opening_balance"


def _derive_status(tx: TransactionIn, today: date) -> str:
    if tx.paymentDate is not None:
        return "Paid"
    return "Overdue" if tx.dueDate < today else "Pending"


def _row_to_tx(row: sqlite3.Row) -> Transaction:
    return Transaction(
        transactionId=row["transaction_id"],
        party=row["party"],
        type=row["type"],
        amount=round(float(row["amount"]), 2),
        invoiceDate=row["invoice_date"],
        dueDate=row["due_date"],
        paymentDate=row["payment_date"],
        status=row["status"],
    )


def _params(company_id: int, tx: TransactionIn, today: date) -> tuple:
    status = tx.status or _derive_status(tx, today)
    return (
        company_id,
        tx.transactionId,
        tx.party,
        tx.type,
        tx.amount,
        tx.invoiceDate.isoformat(),
        tx.dueDate.isoformat(),
        tx.paymentDate.isoformat() if tx.paymentDate else None,
        status,
    )


def _build_filter_clause(
    company_id: int,
    *,
    search: str | None = None,
    tx_type: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> tuple[str, list]:
    clauses = ["company_id = ?"]
    args: list = [company_id]
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append("(transaction_id LIKE ? OR party LIKE ?)")
        args.extend([pattern, pattern])
    if tx_type in ("Incoming", "Outgoing"):
        clauses.append("type = ?")
        args.append(tx_type)
    if status in ("Paid", "Pending", "Overdue"):
        clauses.append("status = ?")
        args.append(status)
    if date_from:
        clauses.append("invoice_date >= ?")
        args.append(date_from)
    if date_to:
        clauses.append("invoice_date <= ?")
        args.append(date_to)
    return " AND ".join(clauses), args


def list_transactions(
    conn: sqlite3.Connection,
    company_id: int,
    *,
    search: str | None = None,
    tx_type: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[Transaction]:
    where, args = _build_filter_clause(
        company_id, search=search, tx_type=tx_type, status=status, date_from=date_from, date_to=date_to
    )
    rows = conn.execute(
        f"SELECT * FROM transactions WHERE {where} ORDER BY invoice_date DESC, transaction_id",
        args,
    ).fetchall()
    return [_row_to_tx(r) for r in rows]


def list_transactions_paginated(
    conn: sqlite3.Connection,
    company_id: int,
    *,
    search: str | None = None,
    tx_type: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict:
    where, args = _build_filter_clause(
        company_id, search=search, tx_type=tx_type, status=status, date_from=date_from, date_to=date_to
    )
    total = int(conn.execute(f"SELECT COUNT(*) FROM transactions WHERE {where}", args).fetchone()[0])
    total_pages = max(1, (total + page_size - 1) // page_size)
    current = max(1, min(page, total_pages))
    offset = (current - 1) * page_size
    rows = conn.execute(
        f"SELECT * FROM transactions WHERE {where} ORDER BY invoice_date DESC, transaction_id LIMIT ? OFFSET ?",
        [*args, page_size, offset],
    ).fetchall()
    return {
        "items": [_row_to_tx(r) for r in rows],
        "total": total,
        "page": current,
        "pageSize": page_size,
        "totalPages": total_pages,
    }


def get_by_id(conn: sqlite3.Connection, company_id: int, transaction_id: str) -> Transaction | None:
    row = conn.execute(
        "SELECT * FROM transactions WHERE company_id = ? AND transaction_id = ?",
        (company_id, transaction_id),
    ).fetchone()
    return _row_to_tx(row) if row else None


def exists(conn: sqlite3.Connection, company_id: int, transaction_id: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM transactions WHERE company_id = ? AND transaction_id = ?",
            (company_id, transaction_id),
        ).fetchone()
        is not None
    )


def insert(conn: sqlite3.Connection, company_id: int, tx: TransactionIn, today: date) -> Transaction:
    conn.execute(
        "INSERT INTO transactions "
        "(company_id, transaction_id, party, type, amount, invoice_date, due_date, payment_date, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        _params(company_id, tx, today),
    )
    created = get_by_id(conn, company_id, tx.transactionId)
    assert created is not None
    return created


def bulk_import(
    conn: sqlite3.Connection,
    company_id: int,
    transactions: Iterable[TransactionIn],
    today: date,
) -> tuple[int, int]:
    """Atomically insert fresh transactions, skipping existing and in-batch duplicate IDs."""
    existing_ids = {
        r[0]
        for r in conn.execute("SELECT transaction_id FROM transactions WHERE company_id = ?", (company_id,)).fetchall()
    }
    seen: set[str] = set()
    to_insert: list[tuple] = []
    skipped = 0
    for tx in transactions:
        if tx.transactionId in existing_ids or tx.transactionId in seen:
            skipped += 1
            continue
        seen.add(tx.transactionId)
        to_insert.append(_params(company_id, tx, today))
    if to_insert:
        conn.executemany(
            "INSERT INTO transactions "
            "(company_id, transaction_id, party, type, amount, invoice_date, due_date, payment_date, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            to_insert,
        )
    return len(to_insert), skipped


def replace(
    conn: sqlite3.Connection,
    company_id: int,
    transaction_id: str,
    tx: TransactionIn,
    today: date,
) -> Transaction | None:
    status = tx.status or _derive_status(tx, today)
    cur = conn.execute(
        "UPDATE transactions "
        "SET transaction_id = ?, party = ?, type = ?, amount = ?, invoice_date = ?, "
        "    due_date = ?, payment_date = ?, status = ?, updated_at = datetime('now') "
        "WHERE company_id = ? AND transaction_id = ?",
        (
            tx.transactionId,
            tx.party,
            tx.type,
            tx.amount,
            tx.invoiceDate.isoformat(),
            tx.dueDate.isoformat(),
            tx.paymentDate.isoformat() if tx.paymentDate else None,
            status,
            company_id,
            transaction_id,
        ),
    )
    if cur.rowcount == 0:
        return None
    return get_by_id(conn, company_id, tx.transactionId)


def delete(conn: sqlite3.Connection, company_id: int, transaction_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM transactions WHERE company_id = ? AND transaction_id = ?",
        (company_id, transaction_id),
    )
    return cur.rowcount > 0


def get_opening_balance(conn: sqlite3.Connection, company_id: int) -> float | None:
    row = conn.execute(
        "SELECT value FROM settings WHERE company_id = ? AND key = ?",
        (company_id, OPENING_BALANCE_KEY),
    ).fetchone()
    return float(row["value"]) if row else None


def set_opening_balance(conn: sqlite3.Connection, company_id: int, amount: float) -> None:
    conn.execute(
        "INSERT INTO settings (company_id, key, value, updated_at) VALUES (?, ?, ?, datetime('now')) "
        "ON CONFLICT(company_id, key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (company_id, OPENING_BALANCE_KEY, repr(float(amount))),
    )


def record_audit(
    conn: sqlite3.Connection,
    company_id: int,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    metadata: dict | None = None,
    now: float | None = None,
) -> None:
    """Append an immutable audit log entry for financial mutations."""
    conn.execute(
        "INSERT INTO audit_events (company_id, user_id, action, entity_type, entity_id, metadata_json, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            company_id,
            user_id,
            action,
            entity_type,
            entity_id,
            json.dumps(metadata, default=str) if metadata is not None else None,
            int(now if now is not None else time.time()),
        ),
    )
