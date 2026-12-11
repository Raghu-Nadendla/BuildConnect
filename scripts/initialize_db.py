"""Database initialization script for BuildConnect (Local XAMPP & Cloud MySQL)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import mysql.connector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.connection import get_db_config  # noqa: E402


def _split_sql_statements(sql_text: str) -> list[str]:
    statements: list[str] = []
    buff: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(sql_text)
    while i < n:
        ch = sql_text[i]
        # Skip -- line comments outside quotes
        if not in_single and not in_double and ch == "-" and i + 1 < n and sql_text[i + 1] == "-":
            while i < n and sql_text[i] != "\n":
                i += 1
            continue
        if ch == "'" and not in_double:
            if i == 0 or sql_text[i - 1] != "\\":
                in_single = not in_single
        elif ch == '"' and not in_single:
            if i == 0 or sql_text[i - 1] != "\\":
                in_double = not in_double
        if ch == ";" and not in_single and not in_double:
            stmt = "".join(buff).strip()
            if stmt:
                statements.append(stmt)
            buff = []
        else:
            buff.append(ch)
        i += 1
    tail = "".join(buff).strip()
    if tail:
        statements.append(tail)
    return statements


def run_sql_file(cursor, path: Path, skip_create_db: bool = False) -> int:
    sql_text = path.read_text(encoding="utf-8")
    stmts = _split_sql_statements(sql_text)
    executed = 0
    for stmt in stmts:
        upper = stmt.upper().lstrip()
        if skip_create_db and (upper.startswith("CREATE DATABASE") or upper.startswith("USE ")):
            continue
        cursor.execute(stmt)
        executed += 1
    return executed


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize BuildConnect MySQL database.")
    parser.add_argument("--with-seed", action="store_true", help="Also load demonstration seed data from database/seed.sql")
    parser.add_argument("--cloud-managed-db", action="store_true", help="Skip CREATE DATABASE / USE when cloud provider pre-creates database")
    args = parser.parse_args()

    cfg = get_db_config()
    cfg.pop("pool_size", None)
    target_db = cfg.pop("database")

    if args.cloud_managed_db:
        cfg["database"] = target_db

    print(f"Connecting to MySQL at {cfg['host']}:{cfg['port']} (SSL disabled={cfg.get('ssl_disabled')})...")
    conn = mysql.connector.connect(**cfg)
    try:
        cur = conn.cursor()
        schema_path = PROJECT_ROOT / "database" / "schema.sql"
        count = run_sql_file(cur, schema_path, skip_create_db=args.cloud_managed_db)
        conn.commit()
        print(f"Applied schema.sql ({count} statements).")

        if args.with_seed:
            seed_path = PROJECT_ROOT / "database" / "seed.sql"
            scount = run_sql_file(cur, seed_path, skip_create_db=args.cloud_managed_db)
            conn.commit()
            print(f"Applied seed.sql ({scount} statements).")

        cur.execute("SELECT COUNT(*) FROM categories")
        cat_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM users")
        usr_cnt = cur.fetchone()[0]
        print(f"Verification complete: categories={cat_cnt}, users={usr_cnt}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
