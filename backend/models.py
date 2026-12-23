"""SQLAlchemy 2.x schema metadata for PostgreSQL (and SQLite) via Alembic.

Money columns use NUMERIC(14, 2) so PostgreSQL stores exact decimal values without binary float drift.
"""
from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)

metadata = MetaData()

companies = Table(
    "companies",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(120), nullable=False),
    Column("gstin", String(15), nullable=True),
    Column("created_at", BigInteger, nullable=False),
    CheckConstraint("gstin IS NULL OR length(gstin) = 15", name="ck_companies_gstin_len"),
)
Index(
    "idx_companies_gstin",
    companies.c.gstin,
    unique=True,
    postgresql_where=companies.c.gstin.is_not(None) & (companies.c.gstin != ""),
    sqlite_where=companies.c.gstin.is_not(None) & (companies.c.gstin != ""),
)

users = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("email", String(254), nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    Column("role", String(32), nullable=False),
    Column("is_active", Boolean, nullable=False, server_default="1"),
    Column("created_at", BigInteger, nullable=False),
    Column("last_login_at", BigInteger, nullable=True),
    Column("full_name", String(100), nullable=True),
    Column("phone", String(20), nullable=True),
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="SET NULL"), nullable=True),
    CheckConstraint("role IN ('SUPER_ADMIN','OWNER','MANAGER','ACCOUNTANT')", name="ck_users_role"),
)
Index("idx_users_company", users.c.company_id)

sessions = Table(
    "sessions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("token_hash", String(64), nullable=False, unique=True),
    Column("created_at", BigInteger, nullable=False),
    Column("last_seen_at", BigInteger, nullable=False),
    Column("expires_at", BigInteger, nullable=False),
    Column("remember", Boolean, nullable=False, server_default="0"),
    Column("revoked_at", BigInteger, nullable=True),
)
Index("idx_sessions_user", sessions.c.user_id)

transactions = Table(
    "transactions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
    Column("transaction_id", String(64), nullable=False),
    Column("party", String(200), nullable=False),
    Column("type", String(16), nullable=False),
    Column("amount", Numeric(14, 2), nullable=False),
    Column("invoice_date", Date, nullable=False),
    Column("due_date", Date, nullable=False),
    Column("payment_date", Date, nullable=True),
    Column("status", String(16), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("company_id", "transaction_id", name="uq_transactions_company_txid"),
    CheckConstraint("type IN ('Incoming','Outgoing')", name="ck_transactions_type"),
    CheckConstraint("status IN ('Paid','Pending','Overdue')", name="ck_transactions_status"),
    CheckConstraint("amount > 0", name="ck_transactions_amount_pos"),
    CheckConstraint("due_date >= invoice_date", name="ck_transactions_due_after_invoice"),
)
Index("idx_transactions_company_date", transactions.c.company_id, transactions.c.invoice_date.desc(), transactions.c.transaction_id)
Index("idx_transactions_company_status", transactions.c.company_id, transactions.c.status)

settings_table = Table(
    "settings",
    metadata,
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True),
    Column("key", String(64), primary_key=True),
    Column("value", Text, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

audit_events = Table(
    "audit_events",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    Column("action", String(64), nullable=False),
    Column("entity_type", String(64), nullable=False),
    Column("entity_id", String(64), nullable=True),
    Column("metadata_json", Text, nullable=True),
    Column("created_at", BigInteger, nullable=False),
)
Index("idx_audit_company_time", audit_events.c.company_id, audit_events.c.created_at.desc())

orders = Table(
    "orders",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
    Column("order_id", String(64), nullable=False),
    Column("counterparty", String(200), nullable=False),
    Column("order_type", String(32), nullable=False),
    Column("item", String(200), nullable=False),
    Column("quantity", Numeric(14, 2), nullable=False),
    Column("unit_price", Numeric(14, 2), nullable=False),
    Column("total_amount", Numeric(14, 2), nullable=False),
    Column("order_date", Date, nullable=False),
    Column("expected_delivery", Date, nullable=False),
    Column("status", String(24), nullable=False),
    Column("notes", Text, nullable=False, server_default=""),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("company_id", "order_id", name="uq_orders_company_orderid"),
    CheckConstraint("order_type IN ('Sales Order','Purchase Order')", name="ck_orders_type"),
    CheckConstraint("status IN ('Draft','Confirmed','In Production','Delivered','Cancelled')", name="ck_orders_status"),
)
Index("idx_orders_company_date", orders.c.company_id, orders.c.order_date.desc(), orders.c.order_id)

manufacturing_runs = Table(
    "manufacturing_runs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
    Column("run_id", String(64), nullable=False),
    Column("product_name", String(200), nullable=False),
    Column("order_ref", String(64), nullable=True),
    Column("machine_line", String(100), nullable=False, server_default="Line A"),
    Column("batch_size", Numeric(14, 2), nullable=False),
    Column("completed_qty", Numeric(14, 2), nullable=False, server_default="0"),
    Column("unit_cost", Numeric(14, 2), nullable=False, server_default="0"),
    Column("total_cost", Numeric(14, 2), nullable=False, server_default="0"),
    Column("start_date", Date, nullable=False),
    Column("target_date", Date, nullable=False),
    Column("status", String(24), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("company_id", "run_id", name="uq_mfg_company_runid"),
    CheckConstraint("status IN ('Planned','In Progress','Quality Check','Completed','Delayed')", name="ck_mfg_status"),
)
Index("idx_mfg_company_date", manufacturing_runs.c.company_id, manufacturing_runs.c.target_date.asc(), manufacturing_runs.c.run_id)

ai_chat_messages = Table(
    "ai_chat_messages",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("company_id", Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    Column("role", String(16), nullable=False),
    Column("content", Text, nullable=False),
    Column("created_at", BigInteger, nullable=False),
    CheckConstraint("role IN ('user','assistant')", name="ck_ai_chat_role"),
)
Index("idx_ai_chat_company_time", ai_chat_messages.c.company_id, ai_chat_messages.c.id.asc())
