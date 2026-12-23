"""Production SQLAlchemy 2.x Core data layer supporting BOTH PostgreSQL and SQLite.

When `DATABASE_URL` is configured (e.g. Render managed PostgreSQL), all queries execute
natively against PostgreSQL with exact NUMERIC(14,2) money, proper DATE/BOOLEAN types,
and pooled connections. When `DATABASE_URL` is empty (local dev / pytest), the exact same
queries execute against the local SQLite database file.
"""
from __future__ import annotations

import json
import time
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from threading import Lock
from typing import Iterable, Iterator

from sqlalchemy import Engine, and_, create_engine, delete, func, insert, or_, select, text, update
from sqlalchemy.exc import IntegrityError

from auth_service import ROLES, TOUCH_INTERVAL_SECONDS, session_limits
from config import Settings
from models import (
    ai_chat_messages,
    audit_events,
    companies,
    manufacturing_runs,
    metadata,
    orders,
    sessions,
    settings_table,
    transactions,
    users,
)
from schemas import ManufacturingRunIn, OrderIn, Transaction, TransactionIn
from security import hash_password, hash_token, new_token, verify_password

OPENING_BALANCE_KEY = "opening_balance"

_engines: dict[str, Engine] = {}
_engine_lock = Lock()


class DuplicateEmailError(Exception):
    pass


class DuplicateGstinError(Exception):
    pass


def get_engine(settings: Settings) -> Engine:
    """Return a cached SQLAlchemy 2.x engine for the given settings URL."""
    url = settings.effective_database_url
    with _engine_lock:
        engine = _engines.get(url)
        if engine is None:
            kwargs: dict = {"pool_pre_ping": True, "future": True}
            if url.startswith("sqlite"):
                kwargs["connect_args"] = {"check_same_thread": False, "timeout": 10}
            else:
                kwargs["pool_size"] = 5
                kwargs["max_overflow"] = 5
            engine = create_engine(url, **kwargs)
            _engines[url] = engine
        return engine


def init_app_schema(settings: Settings) -> None:
    """Ensure all 9 tables exist on PostgreSQL (idempotent; Alembic remains primary in CI/prod)."""
    if settings.is_postgres:
        metadata.create_all(get_engine(settings))


@contextmanager
def db_session(settings: Settings) -> Iterator:
    """Transactional SQLAlchemy connection: commits on success, rolls back on error."""
    engine = get_engine(settings)
    with engine.begin() as conn:
        yield conn


def ping(settings: Settings) -> None:
    with get_engine(settings).connect() as conn:
        conn.execute(text("SELECT 1")).fetchone()


def _to_date(val) -> date | None:
    if val is None:
        return None
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val))


def _to_iso(val) -> str:
    return val.isoformat() if isinstance(val, date) else str(val)


def _to_float(val) -> float:
    return round(float(val if val is not None else 0), 2)


def _derive_status(tx: TransactionIn, today: date) -> str:
    if tx.paymentDate is not None:
        return "Paid"
    return "Overdue" if tx.dueDate < today else "Pending"


# ── Auth & Registration ──────────────────────────────────────────────────────

def authenticate_user(conn, email: str, password: str) -> dict | None:
    row = conn.execute(select(users).where(func.lower(users.c.email) == email.lower())).mappings().first()
    ok, needs_rehash = verify_password(row["password_hash"] if row else None, password)
    if row is None or not ok or not bool(row["is_active"]):
        return None
    if needs_rehash:
        conn.execute(
            update(users).where(users.c.id == row["id"]).values(password_hash=hash_password(password))
        )
    return dict(row)


def create_user_record(
    conn,
    email: str,
    password: str,
    role: str,
    now: float,
    *,
    company_id: int | None = None,
    full_name: str | None = None,
    phone: str | None = None,
) -> int:
    if role not in ROLES:
        raise ValueError(f"Unknown role {role!r}.")
    res = conn.execute(
        insert(users)
        .values(
            email=email.lower(),
            password_hash=hash_password(password),
            role=role,
            is_active=True,
            created_at=int(now),
            company_id=company_id,
            full_name=full_name,
            phone=phone,
        )
        .returning(users.c.id)
    )
    return int(res.scalar_one())


def register_owner_record(
    conn,
    *,
    full_name: str,
    email: str,
    password_hash: str,
    company_name: str,
    phone: str,
    gstin: str | None,
    now: float,
) -> tuple[int, int]:
    """Create company + OWNER atomically on PostgreSQL or SQLite."""
    norm_email = email.lower()
    if conn.execute(select(users.c.id).where(func.lower(users.c.email) == norm_email)).first() is not None:
        raise DuplicateEmailError()
    if gstin:
        if conn.execute(select(companies.c.id).where(companies.c.gstin == gstin)).first() is not None:
            raise DuplicateGstinError()
    try:
        company_id = int(
            conn.execute(
                insert(companies)
                .values(name=company_name, gstin=gstin, created_at=int(now))
                .returning(companies.c.id)
            ).scalar_one()
        )
        user_id = int(
            conn.execute(
                insert(users)
                .values(
                    email=norm_email,
                    password_hash=password_hash,
                    role="OWNER",
                    is_active=True,
                    created_at=int(now),
                    full_name=full_name,
                    phone=phone,
                    company_id=company_id,
                )
                .returning(users.c.id)
            ).scalar_one()
        )
        return user_id, company_id
    except IntegrityError as exc:
        msg = str(exc).lower()
        if "gstin" in msg:
            raise DuplicateGstinError() from exc
        if "email" in msg:
            raise DuplicateEmailError() from exc
        raise


def create_session_record(conn, settings: Settings, user_id: int, remember: bool, now: float) -> str:
    lifetime, _ = session_limits(settings, remember)
    raw = new_token()
    conn.execute(
        insert(sessions).values(
            user_id=user_id,
            token_hash=hash_token(raw),
            created_at=int(now),
            last_seen_at=int(now),
            expires_at=int(now) + lifetime,
            remember=bool(remember),
        )
    )
    conn.execute(update(users).where(users.c.id == user_id).values(last_login_at=int(now)))
    return raw


def resolve_session_record(conn, settings: Settings, raw_token: str, now: float) -> dict | None:
    stmt = (
        select(
            sessions.c.id.label("session_id"),
            sessions.c.user_id,
            sessions.c.created_at,
            sessions.c.last_seen_at,
            sessions.c.expires_at,
            sessions.c.remember,
            sessions.c.revoked_at,
            users.c.email,
            users.c.role,
            users.c.is_active,
            users.c.company_id,
            users.c.full_name,
        )
        .select_from(sessions.join(users, users.c.id == sessions.c.user_id))
        .where(sessions.c.token_hash == hash_token(raw_token))
    )
    row = conn.execute(stmt).mappings().first()
    if row is None or row["revoked_at"] is not None:
        return None
    _, idle_limit = session_limits(settings, bool(row["remember"]))
    if now >= row["expires_at"] or now - row["last_seen_at"] > idle_limit or not bool(row["is_active"]):
        conn.execute(
            update(sessions)
            .where(and_(sessions.c.id == row["session_id"], sessions.c.revoked_at.is_(None)))
            .values(revoked_at=int(now))
        )
        return None
    if now - row["last_seen_at"] >= TOUCH_INTERVAL_SECONDS:
        conn.execute(
            update(sessions).where(sessions.c.id == row["session_id"]).values(last_seen_at=int(now))
        )
    return dict(row)


def revoke_session_record(conn, raw_token: str, now: float) -> None:
    conn.execute(
        update(sessions)
        .where(and_(sessions.c.token_hash == hash_token(raw_token), sessions.c.revoked_at.is_(None)))
        .values(revoked_at=int(now))
    )


def purge_sessions_records(conn, now: float) -> int:
    res = conn.execute(
        delete(sessions).where(
            or_(
                sessions.c.expires_at < int(now),
                and_(sessions.c.revoked_at.is_not(None), sessions.c.revoked_at < int(now) - 86_400),
            )
        )
    )
    return int(res.rowcount or 0)


# ── Transactions ─────────────────────────────────────────────────────────────

def _row_to_tx(row) -> Transaction:
    return Transaction(
        transactionId=row["transaction_id"],
        party=row["party"],
        type=row["type"],
        amount=_to_float(row["amount"]),
        invoiceDate=_to_date(row["invoice_date"]),
        dueDate=_to_date(row["due_date"]),
        paymentDate=_to_date(row["payment_date"]),
        status=row["status"],
    )


def _tx_conditions(
    company_id: int,
    *,
    search: str | None = None,
    tx_type: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list:
    conds = [transactions.c.company_id == company_id]
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conds.append(or_(transactions.c.transaction_id.ilike(pattern), transactions.c.party.ilike(pattern)))
    if tx_type in ("Incoming", "Outgoing"):
        conds.append(transactions.c.type == tx_type)
    if status in ("Paid", "Pending", "Overdue"):
        conds.append(transactions.c.status == status)
    if date_from:
        conds.append(transactions.c.invoice_date >= date.fromisoformat(date_from))
    if date_to:
        conds.append(transactions.c.invoice_date <= date.fromisoformat(date_to))
    return conds


def list_transactions(
    conn,
    company_id: int,
    *,
    search: str | None = None,
    tx_type: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[Transaction]:
    conds = _tx_conditions(company_id, search=search, tx_type=tx_type, status=status, date_from=date_from, date_to=date_to)
    stmt = (
        select(transactions)
        .where(and_(*conds))
        .order_by(transactions.c.invoice_date.desc(), transactions.c.transaction_id)
    )
    return [_row_to_tx(r) for r in conn.execute(stmt).mappings().all()]


def list_transactions_paginated(
    conn,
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
    conds = _tx_conditions(company_id, search=search, tx_type=tx_type, status=status, date_from=date_from, date_to=date_to)
    total = int(conn.execute(select(func.count()).select_from(transactions).where(and_(*conds))).scalar_one())
    total_pages = max(1, (total + page_size - 1) // page_size)
    current = max(1, min(page, total_pages))
    stmt = (
        select(transactions)
        .where(and_(*conds))
        .order_by(transactions.c.invoice_date.desc(), transactions.c.transaction_id)
        .limit(page_size)
        .offset((current - 1) * page_size)
    )
    items = [_row_to_tx(r) for r in conn.execute(stmt).mappings().all()]
    return {"items": items, "total": total, "page": current, "pageSize": page_size, "totalPages": total_pages}


def tx_exists(conn, company_id: int, transaction_id: str) -> bool:
    stmt = select(transactions.c.id).where(
        and_(transactions.c.company_id == company_id, transactions.c.transaction_id == transaction_id)
    )
    return conn.execute(stmt).first() is not None


def get_tx_by_id(conn, company_id: int, transaction_id: str) -> Transaction | None:
    stmt = select(transactions).where(
        and_(transactions.c.company_id == company_id, transactions.c.transaction_id == transaction_id)
    )
    row = conn.execute(stmt).mappings().first()
    return _row_to_tx(row) if row else None


def insert_tx(conn, company_id: int, tx: TransactionIn, today: date) -> Transaction:
    status = tx.status or _derive_status(tx, today)
    conn.execute(
        insert(transactions).values(
            company_id=company_id,
            transaction_id=tx.transactionId,
            party=tx.party,
            type=tx.type,
            amount=Decimal(str(tx.amount)),
            invoice_date=tx.invoiceDate,
            due_date=tx.dueDate,
            payment_date=tx.paymentDate,
            status=status,
        )
    )
    created = get_tx_by_id(conn, company_id, tx.transactionId)
    assert created is not None
    return created


def bulk_import_tx(conn, company_id: int, items: Iterable[TransactionIn], today: date) -> tuple[int, int]:
    existing = {
        r[0]
        for r in conn.execute(
            select(transactions.c.transaction_id).where(transactions.c.company_id == company_id)
        ).all()
    }
    seen: set[str] = set()
    rows_to_insert: list[dict] = []
    skipped = 0
    for tx in items:
        if tx.transactionId in existing or tx.transactionId in seen:
            skipped += 1
            continue
        seen.add(tx.transactionId)
        rows_to_insert.append({
            "company_id": company_id,
            "transaction_id": tx.transactionId,
            "party": tx.party,
            "type": tx.type,
            "amount": Decimal(str(tx.amount)),
            "invoice_date": tx.invoiceDate,
            "due_date": tx.dueDate,
            "payment_date": tx.paymentDate,
            "status": tx.status or _derive_status(tx, today),
        })
    if rows_to_insert:
        conn.execute(insert(transactions), rows_to_insert)
    return len(rows_to_insert), skipped


def replace_tx(conn, company_id: int, original_id: str, tx: TransactionIn, today: date) -> Transaction | None:
    status = tx.status or _derive_status(tx, today)
    res = conn.execute(
        update(transactions)
        .where(and_(transactions.c.company_id == company_id, transactions.c.transaction_id == original_id))
        .values(
            transaction_id=tx.transactionId,
            party=tx.party,
            type=tx.type,
            amount=Decimal(str(tx.amount)),
            invoice_date=tx.invoiceDate,
            due_date=tx.dueDate,
            payment_date=tx.paymentDate,
            status=status,
            updated_at=func.now(),
        )
    )
    if (res.rowcount or 0) == 0:
        return None
    return get_tx_by_id(conn, company_id, tx.transactionId)


def delete_tx(conn, company_id: int, transaction_id: str) -> bool:
    res = conn.execute(
        delete(transactions).where(
            and_(transactions.c.company_id == company_id, transactions.c.transaction_id == transaction_id)
        )
    )
    return (res.rowcount or 0) > 0


# ── Opening Balance & Audit ──────────────────────────────────────────────────

def get_opening_balance(conn, company_id: int) -> float | None:
    row = conn.execute(
        select(settings_table.c.value).where(
            and_(settings_table.c.company_id == company_id, settings_table.c.key == OPENING_BALANCE_KEY)
        )
    ).first()
    return float(row[0]) if row else None


def set_opening_balance(conn, company_id: int, amount: float) -> None:
    existing = conn.execute(
        select(settings_table.c.key).where(
            and_(settings_table.c.company_id == company_id, settings_table.c.key == OPENING_BALANCE_KEY)
        )
    ).first()
    if existing:
        conn.execute(
            update(settings_table)
            .where(and_(settings_table.c.company_id == company_id, settings_table.c.key == OPENING_BALANCE_KEY))
            .values(value=repr(float(amount)), updated_at=func.now())
        )
    else:
        conn.execute(
            insert(settings_table).values(
                company_id=company_id, key=OPENING_BALANCE_KEY, value=repr(float(amount))
            )
        )


def record_audit(
    conn,
    company_id: int,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    metadata_dict: dict | None = None,
    now: float | None = None,
) -> None:
    conn.execute(
        insert(audit_events).values(
            company_id=company_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_json=json.dumps(metadata_dict, default=str) if metadata_dict is not None else None,
            created_at=int(now if now is not None else time.time()),
        )
    )


# ── Orders ───────────────────────────────────────────────────────────────────

def _row_to_order(row) -> dict:
    return {
        "orderId": row["order_id"],
        "counterparty": row["counterparty"],
        "orderType": row["order_type"],
        "item": row["item"],
        "quantity": _to_float(row["quantity"]),
        "unitPrice": _to_float(row["unit_price"]),
        "totalAmount": _to_float(row["total_amount"]),
        "orderDate": _to_iso(row["order_date"]),
        "expectedDelivery": _to_iso(row["expected_delivery"]),
        "status": row["status"],
        "notes": row["notes"] or "",
    }


def list_orders(conn, company_id: int, *, order_type: str | None = None, status: str | None = None, search: str | None = None) -> list[dict]:
    conds = [orders.c.company_id == company_id]
    if order_type in ("Sales Order", "Purchase Order"):
        conds.append(orders.c.order_type == order_type)
    if status:
        conds.append(orders.c.status == status)
    if search and search.strip():
        p = f"%{search.strip()}%"
        conds.append(or_(orders.c.order_id.ilike(p), orders.c.counterparty.ilike(p), orders.c.item.ilike(p)))
    stmt = select(orders).where(and_(*conds)).order_by(orders.c.order_date.desc(), orders.c.order_id)
    return [_row_to_order(r) for r in conn.execute(stmt).mappings().all()]


def order_exists(conn, company_id: int, order_id: str) -> bool:
    return (
        conn.execute(
            select(orders.c.id).where(and_(orders.c.company_id == company_id, orders.c.order_id == order_id))
        ).first()
        is not None
    )


def create_order(conn, company_id: int, body: OrderIn) -> dict:
    total = round(body.quantity * body.unitPrice, 2)
    conn.execute(
        insert(orders).values(
            company_id=company_id,
            order_id=body.orderId,
            counterparty=body.counterparty,
            order_type=body.orderType,
            item=body.item,
            quantity=Decimal(str(body.quantity)),
            unit_price=Decimal(str(body.unitPrice)),
            total_amount=Decimal(str(total)),
            order_date=body.orderDate,
            expected_delivery=body.expectedDelivery,
            status=body.status,
            notes=body.notes.strip(),
        )
    )
    row = conn.execute(
        select(orders).where(and_(orders.c.company_id == company_id, orders.c.order_id == body.orderId))
    ).mappings().one()
    return _row_to_order(row)


def update_order(conn, company_id: int, original_id: str, body: OrderIn) -> dict | None:
    total = round(body.quantity * body.unitPrice, 2)
    res = conn.execute(
        update(orders)
        .where(and_(orders.c.company_id == company_id, orders.c.order_id == original_id))
        .values(
            order_id=body.orderId,
            counterparty=body.counterparty,
            order_type=body.orderType,
            item=body.item,
            quantity=Decimal(str(body.quantity)),
            unit_price=Decimal(str(body.unitPrice)),
            total_amount=Decimal(str(total)),
            order_date=body.orderDate,
            expected_delivery=body.expectedDelivery,
            status=body.status,
            notes=body.notes.strip(),
            updated_at=func.now(),
        )
    )
    if (res.rowcount or 0) == 0:
        return None
    row = conn.execute(
        select(orders).where(and_(orders.c.company_id == company_id, orders.c.order_id == body.orderId))
    ).mappings().one()
    return _row_to_order(row)


def delete_order(conn, company_id: int, order_id: str) -> bool:
    res = conn.execute(delete(orders).where(and_(orders.c.company_id == company_id, orders.c.order_id == order_id)))
    return (res.rowcount or 0) > 0


# ── Manufacturing Runs ───────────────────────────────────────────────────────

def _row_to_run(row) -> dict:
    batch = _to_float(row["batch_size"])
    done = _to_float(row["completed_qty"])
    return {
        "runId": row["run_id"],
        "productName": row["product_name"],
        "orderRef": row["order_ref"],
        "machineLine": row["machine_line"],
        "batchSize": batch,
        "completedQty": done,
        "unitCost": _to_float(row["unit_cost"]),
        "totalCost": _to_float(row["total_cost"]),
        "progressPct": round((done / batch) * 100, 1) if batch > 0 else 0.0,
        "startDate": _to_iso(row["start_date"]),
        "targetDate": _to_iso(row["target_date"]),
        "status": row["status"],
    }


def list_runs(conn, company_id: int, *, status: str | None = None, search: str | None = None) -> list[dict]:
    conds = [manufacturing_runs.c.company_id == company_id]
    if status:
        conds.append(manufacturing_runs.c.status == status)
    if search and search.strip():
        p = f"%{search.strip()}%"
        conds.append(
            or_(
                manufacturing_runs.c.run_id.ilike(p),
                manufacturing_runs.c.product_name.ilike(p),
                manufacturing_runs.c.machine_line.ilike(p),
                func.coalesce(manufacturing_runs.c.order_ref, "").ilike(p),
            )
        )
    stmt = (
        select(manufacturing_runs)
        .where(and_(*conds))
        .order_by(manufacturing_runs.c.target_date.asc(), manufacturing_runs.c.run_id)
    )
    return [_row_to_run(r) for r in conn.execute(stmt).mappings().all()]


def run_exists(conn, company_id: int, run_id: str) -> bool:
    return (
        conn.execute(
            select(manufacturing_runs.c.id).where(
                and_(manufacturing_runs.c.company_id == company_id, manufacturing_runs.c.run_id == run_id)
            )
        ).first()
        is not None
    )


def create_run(conn, company_id: int, body: ManufacturingRunIn) -> dict:
    total_cost = round(body.batchSize * body.unitCost, 2)
    conn.execute(
        insert(manufacturing_runs).values(
            company_id=company_id,
            run_id=body.runId,
            product_name=body.productName,
            order_ref=(body.orderRef or "").strip() or None,
            machine_line=body.machineLine,
            batch_size=Decimal(str(body.batchSize)),
            completed_qty=Decimal(str(body.completedQty)),
            unit_cost=Decimal(str(body.unitCost)),
            total_cost=Decimal(str(total_cost)),
            start_date=body.startDate,
            target_date=body.targetDate,
            status=body.status,
        )
    )
    row = conn.execute(
        select(manufacturing_runs).where(
            and_(manufacturing_runs.c.company_id == company_id, manufacturing_runs.c.run_id == body.runId)
        )
    ).mappings().one()
    return _row_to_run(row)


def update_run(conn, company_id: int, original_id: str, body: ManufacturingRunIn) -> dict | None:
    total_cost = round(body.batchSize * body.unitCost, 2)
    res = conn.execute(
        update(manufacturing_runs)
        .where(and_(manufacturing_runs.c.company_id == company_id, manufacturing_runs.c.run_id == original_id))
        .values(
            run_id=body.runId,
            product_name=body.productName,
            order_ref=(body.orderRef or "").strip() or None,
            machine_line=body.machineLine,
            batch_size=Decimal(str(body.batchSize)),
            completed_qty=Decimal(str(body.completedQty)),
            unit_cost=Decimal(str(body.unitCost)),
            total_cost=Decimal(str(total_cost)),
            start_date=body.startDate,
            target_date=body.targetDate,
            status=body.status,
            updated_at=func.now(),
        )
    )
    if (res.rowcount or 0) == 0:
        return None
    row = conn.execute(
        select(manufacturing_runs).where(
            and_(manufacturing_runs.c.company_id == company_id, manufacturing_runs.c.run_id == body.runId)
        )
    ).mappings().one()
    return _row_to_run(row)


def delete_run(conn, company_id: int, run_id: str) -> bool:
    res = conn.execute(
        delete(manufacturing_runs).where(
            and_(manufacturing_runs.c.company_id == company_id, manufacturing_runs.c.run_id == run_id)
        )
    )
    return (res.rowcount or 0) > 0


# ── AI Chat History ──────────────────────────────────────────────────────────

def list_chat_messages(conn, company_id: int, limit: int = 100) -> list[dict]:
    stmt = (
        select(ai_chat_messages)
        .where(ai_chat_messages.c.company_id == company_id)
        .order_by(ai_chat_messages.c.id.asc())
        .limit(limit)
    )
    return [
        {"id": int(r["id"]), "role": r["role"], "content": r["content"], "createdAt": int(r["created_at"])}
        for r in conn.execute(stmt).mappings().all()
    ]


def append_chat_message(conn, company_id: int, user_id: int | None, role: str, content: str, now: int) -> int:
    res = conn.execute(
        insert(ai_chat_messages)
        .values(company_id=company_id, user_id=user_id, role=role, content=content, created_at=now)
        .returning(ai_chat_messages.c.id)
    )
    return int(res.scalar_one())


def clear_chat_messages(conn, company_id: int) -> None:
    conn.execute(delete(ai_chat_messages).where(ai_chat_messages.c.company_id == company_id))
