"""
backend/app/scripts/migrate_mysql_to_pg.py

Safe ETL, sequence-reset, and parity-verification script for migrating
Swan Drive data from MySQL to PostgreSQL (local Kubuntu or Prisma Postgres
direct endpoint `db.prisma.io:5432?sslmode=require`).

Usage:
    # 1. Read-only hygiene check on source MySQL:
    uv run python -m app.scripts.migrate_mysql_to_pg --source "$MYSQL_URL" --check-only

    # 2. Execute migration + sequence reset + parity verification:
    uv run python -m app.scripts.migrate_mysql_to_pg --source "$MYSQL_URL" --target "$DIRECT_URL" --execute

    # 3. Re-run parity verification only:
    uv run python -m app.scripts.migrate_mysql_to_pg --source "$MYSQL_URL" --target "$DIRECT_URL" --verify-only

Note: Because `pymysql` is removed from production dependencies, run this
script from a migration environment that has both `pymysql` and `psycopg[binary]`
available (e.g., `uv run --with pymysql python -m app.scripts.migrate_mysql_to_pg ...`).
"""
import argparse
from datetime import datetime, timezone
import os
import sys
from typing import Any

from sqlalchemy import MetaData, Table, create_engine, func, select, text
from sqlalchemy.engine import Engine


TABLES_IN_ORDER = (
    "users",
    "file_metadata",
    "user_corpus_state",
    "document_chunks",
)

SEQUENCE_SPECS = (
    ("users", "id"),
    ("file_metadata", "fileid"),
    ("document_chunks", "id"),
)


def normalize_target_url(url: str) -> str:
    """Normalize postgres:// or postgresql:// URLs to postgresql+psycopg://."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _clean_str(val: Any) -> Any:
    """Strip NUL (0x00) bytes rejected by PostgreSQL UTF-8 TEXT/VARCHAR."""
    if isinstance(val, str):
        return val.replace("\x00", "")
    return val


def _to_utc_aware(val: Any) -> Any:
    """Attach UTC timezone to naive MySQL DATETIME values."""
    if isinstance(val, datetime) and val.tzinfo is None:
        return val.replace(tzinfo=timezone.utc)
    return val


def _transform_row(table_name: str, row: dict[str, Any]) -> dict[str, Any]:
    """Normalize row values for PostgreSQL constraints and case-sensitivity."""
    cleaned = {k: _to_utc_aware(_clean_str(v)) for k, v in row.items()}

    if table_name == "users":
        if cleaned.get("email") is not None:
            cleaned["email"] = cleaned["email"].lower().strip()
        if cleaned.get("status") is not None:
            cleaned["status"] = cleaned["status"].lower().strip()

    elif table_name == "file_metadata":
        if "is_indexed" in cleaned and cleaned["is_indexed"] is not None:
            cleaned["is_indexed"] = bool(cleaned["is_indexed"])
        if cleaned.get("status") is not None:
            cleaned["status"] = cleaned["status"].lower().strip()
        if cleaned.get("indexing_status") is not None:
            cleaned["indexing_status"] = cleaned["indexing_status"].upper().strip()

    return cleaned


def run_hygiene_checks(src_engine: Engine) -> list[str]:
    """Run read-only pre-flight checks on source MySQL data. Returns error list."""
    errors: list[str] = []
    with src_engine.connect() as conn:
        dup_emails = conn.execute(
            text(
                """
                SELECT LOWER(TRIM(email)) AS norm_email, COUNT(*) AS cnt
                FROM users
                GROUP BY LOWER(TRIM(email))
                HAVING COUNT(*) > 1
                """
            )
        ).fetchall()
        if dup_emails:
            errors.append(
                f"Case-colliding user emails found ({len(dup_emails)} groups): "
                f"{[r[0] for r in dup_emails[:5]]}"
            )

        orphan_files = conn.execute(
            text(
                "SELECT COUNT(*) FROM file_metadata fm "
                "LEFT JOIN users u ON u.id = fm.userid WHERE u.id IS NULL"
            )
        ).scalar_one()
        if orphan_files:
            errors.append(f"Orphaned file_metadata rows without valid userid: {orphan_files}")

        orphan_chunks = conn.execute(
            text(
                "SELECT COUNT(*) FROM document_chunks dc "
                "LEFT JOIN file_metadata fm ON fm.fileid = dc.file_id WHERE fm.fileid IS NULL"
            )
        ).scalar_one()
        if orphan_chunks:
            errors.append(f"Orphaned document_chunks rows without valid file_id: {orphan_chunks}")

        orphan_state = conn.execute(
            text(
                "SELECT COUNT(*) FROM user_corpus_state ucs "
                "LEFT JOIN users u ON u.id = ucs.user_id WHERE u.id IS NULL"
            )
        ).scalar_one()
        if orphan_state:
            errors.append(f"Orphaned user_corpus_state rows without valid user_id: {orphan_state}")

        nul_chunks = conn.execute(
            text("SELECT COUNT(*) FROM document_chunks WHERE clean_text LIKE CONCAT('%', CHAR(0), '%')")
        ).scalar_one() if src_engine.dialect.name == "mysql" else 0
        print(f"[CHECK] document_chunks containing NUL bytes (will be stripped): {nul_chunks}")

        statuses = conn.execute(text("SELECT DISTINCT indexing_status FROM file_metadata")).fetchall()
        print(f"[CHECK] Distinct file_metadata.indexing_status values: {[r[0] for r in statuses]}")

    return errors


def _reflect_tables(engine: Engine) -> dict[str, Table]:
    meta = MetaData()
    return {name: Table(name, meta, autoload_with=engine) for name in TABLES_IN_ORDER}


def copy_all_tables(src_engine: Engine, dst_engine: Engine, batch_size: int) -> None:
    """Copy all tables from source to target in FK dependency order."""
    src_tables = _reflect_tables(src_engine)
    dst_tables = _reflect_tables(dst_engine)

    with dst_engine.connect() as dst_conn:
        for name in TABLES_IN_ORDER:
            existing = dst_conn.execute(select(func.count()).select_from(dst_tables[name])).scalar_one()
            if existing > 0:
                raise RuntimeError(
                    f"Target table '{name}' is not empty ({existing} rows). "
                    "Aborting to prevent duplicate or partial migration."
                )

    for name in TABLES_IN_ORDER:
        src_tbl = src_tables[name]
        dst_tbl = dst_tables[name]
        order_cols = list(src_tbl.primary_key.columns)

        copied = 0
        with src_engine.connect() as src_conn, dst_engine.begin() as dst_conn:
            stmt = select(src_tbl).order_by(*order_cols)
            result = src_conn.execution_options(stream_results=True).execute(stmt)
            while True:
                batch = result.mappings().fetchmany(batch_size)
                if not batch:
                    break
                payload = [_transform_row(name, dict(row)) for row in batch]
                dst_conn.execute(dst_tbl.insert(), payload)
                copied += len(payload)
        print(f"[ETL  ] Copied {copied} rows into {name}")


def reset_sequences(dst_engine: Engine) -> None:
    """Synchronize PostgreSQL serial/identity sequences to MAX(pk)."""
    with dst_engine.begin() as conn:
        for table_name, pk_col in SEQUENCE_SPECS:
            seq_val = conn.execute(
                text(
                    f"""
                    SELECT setval(
                        pg_get_serial_sequence('{table_name}', '{pk_col}'),
                        COALESCE((SELECT MAX({pk_col}) FROM {table_name}), 1),
                        (SELECT EXISTS (SELECT 1 FROM {table_name}))
                    )
                    """
                )
            ).scalar_one()
            print(f"[SEQ  ] {table_name}.{pk_col} sequence set to {seq_val}")


def verify_parity(src_engine: Engine, dst_engine: Engine) -> bool:
    """Compare row counts and aggregate checksums between source and target."""
    src_tables = _reflect_tables(src_engine)
    dst_tables = _reflect_tables(dst_engine)
    all_ok = True

    with src_engine.connect() as s_conn, dst_engine.connect() as d_conn:
        for name in TABLES_IN_ORDER:
            s_count = s_conn.execute(select(func.count()).select_from(src_tables[name])).scalar_one()
            d_count = d_conn.execute(select(func.count()).select_from(dst_tables[name])).scalar_one()
            match = s_count == d_count
            all_ok = all_ok and match
            print(f"[PARITY] {name:<20} source={s_count:<8} target={d_count:<8} {'OK' if match else 'MISMATCH'}")

        s_size = s_conn.execute(select(func.coalesce(func.sum(src_tables["file_metadata"].c.size_bytes), 0))).scalar_one()
        d_size = d_conn.execute(select(func.coalesce(func.sum(dst_tables["file_metadata"].c.size_bytes), 0))).scalar_one()
        size_ok = int(s_size) == int(d_size)
        all_ok = all_ok and size_ok
        print(f"[PARITY] file_metadata.size_bytes sum: source={s_size} target={d_size} {'OK' if size_ok else 'MISMATCH'}")

        s_rev = s_conn.execute(select(func.coalesce(func.sum(src_tables["user_corpus_state"].c.corpus_revision), 0))).scalar_one()
        d_rev = d_conn.execute(select(func.coalesce(func.sum(dst_tables["user_corpus_state"].c.corpus_revision), 0))).scalar_one()
        rev_ok = int(s_rev) == int(d_rev)
        all_ok = all_ok and rev_ok
        print(f"[PARITY] user_corpus_state.corpus_revision sum: source={s_rev} target={d_rev} {'OK' if rev_ok else 'MISMATCH'}")

    return all_ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate Swan Drive data from MySQL to PostgreSQL")
    parser.add_argument("--source", default=os.getenv("MYSQL_SOURCE_URL"), help="Source MySQL SQLAlchemy URL")
    parser.add_argument(
        "--target",
        default=os.getenv("DIRECT_URL") or os.getenv("DATABASE_URL"),
        help="Target PostgreSQL direct SQLAlchemy URL",
    )
    parser.add_argument("--batch-size", type=int, default=500, help="Insert batch size (default: 500)")
    parser.add_argument("--check-only", action="store_true", help="Run read-only source hygiene checks only")
    parser.add_argument("--verify-only", action="store_true", help="Run source/target parity checks only")
    parser.add_argument("--execute", action="store_true", help="Execute data transfer, sequence reset, and verification")
    args = parser.parse_args()

    if not args.source:
        parser.error("Provide --source or set MYSQL_SOURCE_URL")

    src_engine = create_engine(args.source, pool_pre_ping=True)

    if args.check_only:
        errors = run_hygiene_checks(src_engine)
        if errors:
            for err in errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1
        print("[OK   ] All source hygiene checks passed.")
        return 0

    if not args.target:
        parser.error("Provide --target or set DIRECT_URL / DATABASE_URL")

    dst_url = normalize_target_url(args.target)
    dst_engine = create_engine(dst_url, pool_pre_ping=True)

    if args.verify_only:
        return 0 if verify_parity(src_engine, dst_engine) else 1

    if not args.execute:
        parser.error("Specify one of --check-only, --verify-only, or --execute")

    errors = run_hygiene_checks(src_engine)
    if errors:
        for err in errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 1

    copy_all_tables(src_engine, dst_engine, batch_size=max(1, args.batch_size))
    reset_sequences(dst_engine)
    ok = verify_parity(src_engine, dst_engine)
    if not ok:
        print("[ERROR] Parity verification failed!", file=sys.stderr)
        return 1

    print("[DONE ] Migration, sequence reset, and parity verification succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
