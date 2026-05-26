"""Initialize enterprise.db from schema.sql and seed_data.sql (Windows-friendly)."""
from __future__ import annotations

import sqlite3
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_FILE = ROOT / "enterprise.db"
SCHEMA = ROOT / "schema.sql"
SEED = ROOT / "seed_data.sql"


def run_sql_file(conn: sqlite3.Connection, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    conn.executescript(sql)


def main() -> int:
    for path in (SCHEMA, SEED):
        if not path.is_file():
            print(f"[ERROR] Missing file: {path}", file=sys.stderr)
            return 1

    if DB_FILE.exists():
        DB_FILE.unlink()
        print("[OK] Removed old database")

    try:
        conn = sqlite3.connect(DB_FILE)
        run_sql_file(conn, SCHEMA)
        print("[OK] Applied schema.sql")
        run_sql_file(conn, SEED)
        print("[OK] Applied seed_data.sql")
        conn.commit()

        cur = conn.cursor()
        print("\n--- Verification ---")
        cur.execute("SELECT COUNT(*) FROM employees")
        print(f"  employees: {cur.fetchone()[0]}")
        cur.execute("SELECT COUNT(*) FROM projects")
        print(f"  projects: {cur.fetchone()[0]}")
        cur.execute(
            "SELECT department FROM employees WHERE employee_id='EMP-001'"
        )
        print(f"  Zhang San dept: {cur.fetchone()[0]}")
        cur.execute(
            "SELECT COUNT(*) FROM employees "
            "WHERE department='研发部' AND status='active'"
        )
        print(f"  R&D active count: {cur.fetchone()[0]}")
        conn.close()
    except sqlite3.Error as e:
        print(f"[ERROR] SQLite: {e}", file=sys.stderr)
        traceback.print_exc()
        return 1
    except OSError as e:
        print(f"[ERROR] File I/O: {e}", file=sys.stderr)
        traceback.print_exc()
        return 1

    print(f"\n[OK] Database ready: {DB_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
