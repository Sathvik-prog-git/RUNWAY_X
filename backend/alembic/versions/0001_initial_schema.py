"""Initial PostgreSQL/SQLite production schema for RUNWAY X (all 9 tables).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-23
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("gstin", sa.String(15), nullable=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("gstin IS NULL OR length(gstin) = 15", name="ck_companies_gstin_len"),
    )
    op.create_index(
        "idx_companies_gstin",
        "companies",
        ["gstin"],
        unique=True,
        postgresql_where=sa.text("gstin IS NOT NULL AND gstin <> ''"),
        sqlite_where=sa.text("gstin IS NOT NULL AND gstin <> ''"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("last_login_at", sa.BigInteger(), nullable=True),
        sa.Column("full_name", sa.String(100), nullable=True),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="SET NULL"), nullable=True),
        sa.CheckConstraint("role IN ('SUPER_ADMIN','OWNER','MANAGER','ACCOUNTANT')", name="ck_users_role"),
    )
    op.create_index("idx_users_company", "users", ["company_id"])

    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("last_seen_at", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.Column("remember", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("revoked_at", sa.BigInteger(), nullable=True),
    )
    op.create_index("idx_sessions_user", "sessions", ["user_id"])

    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("transaction_id", sa.String(64), nullable=False),
        sa.Column("party", sa.String(200), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("invoice_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "transaction_id", name="uq_transactions_company_txid"),
        sa.CheckConstraint("type IN ('Incoming','Outgoing')", name="ck_transactions_type"),
        sa.CheckConstraint("status IN ('Paid','Pending','Overdue')", name="ck_transactions_status"),
        sa.CheckConstraint("amount > 0", name="ck_transactions_amount_pos"),
        sa.CheckConstraint("due_date >= invoice_date", name="ck_transactions_due_after_invoice"),
    )
    op.create_index("idx_transactions_company_date", "transactions", ["company_id", sa.text("invoice_date DESC"), "transaction_id"])
    op.create_index("idx_transactions_company_status", "transactions", ["company_id", "status"])

    op.create_table(
        "settings",
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
    )
    op.create_index("idx_audit_company_time", "audit_events", ["company_id", sa.text("created_at DESC")])

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.String(64), nullable=False),
        sa.Column("counterparty", sa.String(200), nullable=False),
        sa.Column("order_type", sa.String(32), nullable=False),
        sa.Column("item", sa.String(200), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 2), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("expected_delivery", sa.Date(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "order_id", name="uq_orders_company_orderid"),
        sa.CheckConstraint("order_type IN ('Sales Order','Purchase Order')", name="ck_orders_type"),
        sa.CheckConstraint("status IN ('Draft','Confirmed','In Production','Delivered','Cancelled')", name="ck_orders_status"),
    )
    op.create_index("idx_orders_company_date", "orders", ["company_id", sa.text("order_date DESC"), "order_id"])

    op.create_table(
        "manufacturing_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("product_name", sa.String(200), nullable=False),
        sa.Column("order_ref", sa.String(64), nullable=True),
        sa.Column("machine_line", sa.String(100), nullable=False, server_default="Line A"),
        sa.Column("batch_size", sa.Numeric(14, 2), nullable=False),
        sa.Column("completed_qty", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("total_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "run_id", name="uq_mfg_company_runid"),
        sa.CheckConstraint("status IN ('Planned','In Progress','Quality Check','Completed','Delayed')", name="ck_mfg_status"),
    )
    op.create_index("idx_mfg_company_date", "manufacturing_runs", ["company_id", sa.text("target_date ASC"), "run_id"])

    op.create_table(
        "ai_chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("role IN ('user','assistant')", name="ck_ai_chat_role"),
    )
    op.create_index("idx_ai_chat_company_time", "ai_chat_messages", ["company_id", sa.text("id ASC")])


def downgrade() -> None:
    op.drop_table("ai_chat_messages")
    op.drop_table("manufacturing_runs")
    op.drop_table("orders")
    op.drop_table("audit_events")
    op.drop_table("settings")
    op.drop_table("transactions")
    op.drop_table("sessions")
    op.drop_table("users")
    op.drop_table("companies")
