"""SQLite persistence (local development). Supabase/Postgres is NOT connected yet.

Path comes from RUNWAY_DB_PATH (default: backend/runway.db). Set RUNWAY_DB_PATH=:memory: in tests.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent / "runway.db"
_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id TEXT PRIMARY KEY,
    party          TEXT NOT NULL,
    type           TEXT NOT NULL CHECK (type IN ('Incoming', 'Outgoing')),
    amount         REAL NOT NULL CHECK (amount > 0),
    invoice_date   TEXT NOT NULL,
    due_date       TEXT NOT NULL,
    payment_date   TEXT,
    status         TEXT NOT NULL CHECK (status IN ('Paid', 'Pending', 'Overdue')),
    created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def get_conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            path = os.environ.get("RUNWAY_DB_PATH", str(DEFAULT_PATH))
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            _conn = sqlite3.connect(path, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.executescript(SCHEMA)
            _conn.commit()
        return _conn


def reset_conn() -> None:
    """Close and forget the connection (used by tests)."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None
