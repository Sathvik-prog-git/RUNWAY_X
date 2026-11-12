"""Data access for transactions."""
from __future__ import annotations

from datetime import date

from db import get_conn
from schemas import Transaction, TransactionIn


def _derive_status(tx: TransactionIn, today: date) -> str:
    if tx.paymentDate is not None:
        return "Paid"
    return "Overdue" if tx.dueDate < today else "Pending"


def _row_to_tx(row) -> Transaction:
    return Transaction(
        transactionId=row["transaction_id"],
        party=row["party"],
        type=row["type"],
        amount=row["amount"],
        invoiceDate=row["invoice_date"],
        dueDate=row["due_date"],
        paymentDate=row["payment_date"],
        status=row["status"],
    )


def _params(tx: TransactionIn, today: date) -> tuple:
    status = tx.status or _derive_status(tx, today)
    return (
        tx.transactionId, tx.party, tx.type, tx.amount,
        tx.invoiceDate.isoformat(), tx.dueDate.isoformat(),
        tx.paymentDate.isoformat() if tx.paymentDate else None,
        status,
    )


def list_transactions() -> list[Transaction]:
    rows = get_conn().execute("SELECT * FROM transactions ORDER BY invoice_date DESC, transaction_id").fetchall()
    return [_row_to_tx(r) for r in rows]


def exists(transaction_id: str) -> bool:
    return get_conn().execute("SELECT 1 FROM transactions WHERE transaction_id = ?", (transaction_id,)).fetchone() is not None


def insert(tx: TransactionIn, today: date) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO transactions (transaction_id, party, type, amount, invoice_date, due_date, payment_date, status)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        _params(tx, today),
    )
    conn.commit()


def replace(transaction_id: str, tx: TransactionIn, today: date) -> bool:
    conn = get_conn()
    p = _params(tx, today)
    cur = conn.execute(
        "UPDATE transactions SET transaction_id = ?, party = ?, type = ?, amount = ?, invoice_date = ?,"
        " due_date = ?, payment_date = ?, status = ? WHERE transaction_id = ?",
        (*p, transaction_id),
    )
    conn.commit()
    return cur.rowcount > 0


def delete(transaction_id: str) -> bool:
    conn = get_conn()
    cur = conn.execute("DELETE FROM transactions WHERE transaction_id = ?", (transaction_id,))
    conn.commit()
    return cur.rowcount > 0


OPENING_BALANCE_KEY = "opening_balance"


def get_opening_balance() -> float | None:
    row = get_conn().execute("SELECT value FROM settings WHERE key = ?", (OPENING_BALANCE_KEY,)).fetchone()
    return float(row["value"]) if row else None


def set_opening_balance(amount: float) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (OPENING_BALANCE_KEY, repr(float(amount))),
    )
    conn.commit()
