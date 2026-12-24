"""Database access layer (SQLite for local development, PostgreSQL-ready via SQLAlchemy/Alembic).

Preserves the exact init_db() contract expected by migrate.py and test_migrations.py:
* Brand-new database: creates base auth tables, runs migrations.upgrade(), and creates app tables.
* Existing database: inspected read-only first; raises SchemaOutOfDateError if pending migrations exist.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import migrations

# Base (version 0) schema. Kept identical to origin/main so migrate.py / test_migrations.py stay exact.
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL,
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    INTEGER NOT NULL,
    last_login_at INTEGER
);

CREATE TABLE IF NOT EXISTS sessions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash   TEXT    NOT NULL UNIQUE,   -- SHA-256 of the cookie token; the raw token is never stored
    created_at   INTEGER NOT NULL,
    last_seen_at INTEGER NOT NULL,
    expires_at   INTEGER NOT NULL,          -- absolute expiry (epoch seconds, UTC)
    remember     INTEGER NOT NULL DEFAULT 0,
    revoked_at   INTEGER
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
"""

# Multi-tenant financial & operations tables (scoped by company_id).
APP_SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id     INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    transaction_id TEXT    NOT NULL,
    party          TEXT    NOT NULL,
    type           TEXT    NOT NULL CHECK (type IN ('Incoming', 'Outgoing')),
    amount         REAL    NOT NULL CHECK (amount > 0),
    invoice_date   TEXT    NOT NULL,
    due_date       TEXT    NOT NULL,
    payment_date   TEXT,
    status         TEXT    NOT NULL CHECK (status IN ('Paid', 'Pending', 'Overdue')),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (company_id, transaction_id)
);

CREATE INDEX IF NOT EXISTS idx_transactions_company_date
    ON transactions(company_id, invoice_date DESC, transaction_id);
CREATE INDEX IF NOT EXISTS idx_transactions_company_status
    ON transactions(company_id, status);

CREATE TABLE IF NOT EXISTS settings (
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    key        TEXT    NOT NULL,
    value      TEXT    NOT NULL,
    updated_at TEXT    NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (company_id, key)
);

CREATE TABLE IF NOT EXISTS audit_events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id    INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    user_id       INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action        TEXT    NOT NULL,
    entity_type   TEXT    NOT NULL,
    entity_id     TEXT,
    metadata_json TEXT,
    created_at    INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_company_time
    ON audit_events(company_id, created_at DESC);

CREATE TABLE IF NOT EXISTS orders (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id           INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    order_id             TEXT    NOT NULL,
    counterparty         TEXT    NOT NULL,
    order_type           TEXT    NOT NULL CHECK (order_type IN ('Sales Order', 'Purchase Order')),
    item                 TEXT    NOT NULL,
    quantity             REAL    NOT NULL CHECK (quantity > 0),
    unit_price           REAL    NOT NULL CHECK (unit_price > 0),
    total_amount         REAL    NOT NULL CHECK (total_amount > 0),
    order_date           TEXT    NOT NULL,
    expected_delivery    TEXT    NOT NULL,
    status               TEXT    NOT NULL CHECK (status IN ('Draft', 'Confirmed', 'In Production', 'Delivered', 'Cancelled')),
    notes                TEXT    NOT NULL DEFAULT '',
    created_at           TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at           TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (company_id, order_id)
);

CREATE INDEX IF NOT EXISTS idx_orders_company_date
    ON orders(company_id, order_date DESC, order_id);

CREATE TABLE IF NOT EXISTS manufacturing_runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id    INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    run_id        TEXT    NOT NULL,
    product_name  TEXT    NOT NULL,
    order_ref     TEXT,
    machine_line  TEXT    NOT NULL DEFAULT 'Line A',
    batch_size    REAL    NOT NULL CHECK (batch_size > 0),
    completed_qty REAL    NOT NULL DEFAULT 0 CHECK (completed_qty >= 0),
    unit_cost     REAL    NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    total_cost    REAL    NOT NULL DEFAULT 0 CHECK (total_cost >= 0),
    start_date    TEXT    NOT NULL,
    target_date   TEXT    NOT NULL,
    status        TEXT    NOT NULL CHECK (status IN ('Planned', 'In Progress', 'Quality Check', 'Completed', 'Delayed')),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at    TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (company_id, run_id)
);

CREATE INDEX IF NOT EXISTS idx_mfg_company_date
    ON manufacturing_runs(company_id, target_date ASC, run_id);

CREATE TABLE IF NOT EXISTS ai_chat_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    role       TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT    NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ai_chat_company_time
    ON ai_chat_messages(company_id, id ASC);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connection(path: str) -> Iterator[sqlite3.Connection]:
    """Short-lived connection: commits on success, rolls back on error, always closes."""
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_app_tables(conn: sqlite3.Connection) -> None:
    """Idempotently create multi-tenant financial, operations, and AI tables."""
    conn.executescript(APP_SCHEMA)


def _readonly_connection(path: str) -> sqlite3.Connection:
    """A connection that cannot write: used to inspect an existing database without touching it."""
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=10)


def _is_new_database(path: str) -> bool:
    """True only for a missing file, a zero-byte file, or a database with no tables at all."""
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        return True
    conn = _readonly_connection(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0] == 0
    finally:
        conn.close()


def init_db(path: str) -> None:
    """Prepare the SQLite database file.

    * Brand-new database: create base tables, apply migrations.upgrade(), create app tables, enable WAL.
    * Existing database: inspected read-only first so nothing is modified on startup if out of date.
    """
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if _is_new_database(path):
        conn = sqlite3.connect(path, timeout=10, isolation_level=None)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript(SCHEMA)
            migrations.upgrade(conn)
            conn.executescript(APP_SCHEMA)
        finally:
            conn.close()
        return
    conn = _readonly_connection(path)
    try:
        if not migrations.table_exists(conn, "users"):
            raise migrations.SchemaOutOfDateError(
                "This database file has tables but no 'users' table, so it does not look like a RUNWAY X database. "
                "It was left untouched. Check DATABASE_PATH in backend/.env."
            )
        migrations.require_current(conn)
    finally:
        conn.close()


def create_sqlalchemy_engine(database_url: str):
    """Create a SQLAlchemy 2.x engine for PostgreSQL (or SQLite) deployments."""
    from sqlalchemy import create_engine

    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(database_url, **kwargs)
