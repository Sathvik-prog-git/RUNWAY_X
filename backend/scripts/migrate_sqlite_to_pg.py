"""Explicit, non-destructive SQLite -> PostgreSQL migration helper.

Usage:
    python scripts/migrate_sqlite_to_pg.py --sqlite runway_dev.db --postgres postgresql+psycopg://... --dry-run
    python scripts/migrate_sqlite_to_pg.py --sqlite runway_dev.db --postgres postgresql+psycopg://...
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import create_engine, insert, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from models import audit_events, companies, metadata, sessions, settings_table, transactions, users  # noqa: E402


def _read_table(conn: sqlite3.Connection, name: str) -> list[dict]:
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
    if not exists:
        return []
    return [dict(row) for row in conn.execute(f"SELECT * FROM {name}").fetchall()]


def migrate(sqlite_path: Path, pg_url: str, *, dry_run: bool = False) -> None:
    src = sqlite3.connect(sqlite_path.resolve().as_uri() + "?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    try:
        data = {
            "companies": _read_table(src, "companies"),
            "users": _read_table(src, "users"),
            "sessions": _read_table(src, "sessions"),
            "transactions": _read_table(src, "transactions"),
            "settings": _read_table(src, "settings"),
            "audit_events": _read_table(src, "audit_events"),
        }
    finally:
        src.close()

    for name, rows in data.items():
        print(f"Found {len(rows)} row(s) in SQLite table '{name}'")

    if dry_run:
        print("Dry run complete. No target database was modified.")
        return

    engine = create_engine(pg_url, future=True)
    metadata.create_all(engine)
    table_map = {
        "companies": companies,
        "users": users,
        "sessions": sessions,
        "transactions": transactions,
        "settings": settings_table,
        "audit_events": audit_events,
    }
    with engine.begin() as conn:
        for name, tbl in table_map.items():
            rows = data[name]
            if not rows:
                continue
            existing = conn.execute(select(tbl)).first()
            if existing is not None:
                raise RuntimeError(f"Target table '{name}' is not empty. Aborting to prevent overwriting data.")
            conn.execute(insert(tbl), rows)
            print(f"Migrated {len(rows)} row(s) into '{name}'")
    print("SQLite -> PostgreSQL migration completed.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy data from a RUNWAY X SQLite DB to PostgreSQL.")
    parser.add_argument("--sqlite", type=Path, required=True)
    parser.add_argument("--postgres", type=str, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    migrate(args.sqlite, args.postgres, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
