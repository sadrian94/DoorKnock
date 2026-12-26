from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Callable, Optional

from .config import get_db_path

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
SCHEMA_VERSION = 1

# Legacy databases created before explicit versioning may lack columns added to schema.sql.
BASELINE_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("jobs", "analysis_json", "TEXT"),
    ("jobs", "posting_facts", "TEXT"),
    ("jobs", "company_recon_json", "TEXT"),
    ("jobs", "company_recon_status", "TEXT"),
    ("gmail_review_items", "resolution_metadata", "TEXT"),
)

# Existing tables retain their original SQLite defaults. Normalize only newly
# inserted SQLite UTC defaults; leave historical values untouched.
UTC_TRIGGER_COLUMNS: dict[str, tuple[str, ...]] = {
    "jobs": ("created_at", "updated_at"),
    "job_artifacts": ("created_at", "updated_at"),
    "contacts": ("created_at",),
    "outreach_messages": ("created_at", "updated_at"),
    "applications": ("created_at", "updated_at"),
    "timeline_events": ("occurred_at",),
    "gmail_application_messages": ("created_at",),
    "gmail_review_items": ("created_at",),
}

# Forward schema migrations keyed by target integer version (>= 2).
# Each entry is (target_version, migrate_fn(conn)). Bump SCHEMA_VERSION when adding one.
MIGRATIONS: tuple[tuple[int, Callable[[sqlite3.Connection], None]], ...] = ()


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, column_type: str) -> bool:
    if column in _table_columns(conn, table):
        return False
    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")
    return True


def _ensure_baseline_columns(conn: sqlite3.Connection) -> None:
    for table, column, column_type in BASELINE_COLUMNS:
        _ensure_column(conn, table, column, column_type)


def _ensure_utc_insert_triggers(conn: sqlite3.Connection) -> None:
    for table, columns in UTC_TRIGGER_COLUMNS.items():
        for column in columns:
            conn.execute(
                f"""
                CREATE TRIGGER IF NOT EXISTS utc_insert_{table}_{column}
                AFTER INSERT ON {table}
                WHEN NEW.{column} GLOB '????-??-?? ??:??:??'
                BEGIN
                    UPDATE {table}
                    SET {column} = replace(NEW.{column}, ' ', 'T') || 'Z'
                    WHERE rowid = NEW.rowid;
                END
                """
            )


def _apply_migrations(conn: sqlite3.Connection) -> None:
    current_version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    for version, migrate in MIGRATIONS:
        if version > current_version:
            migrate(conn)
            conn.execute(f"PRAGMA user_version = {int(version)}")
            current_version = version
    if current_version < SCHEMA_VERSION:
        conn.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)}")


def init_db(db_path: Optional[Path] = None):
    target_path = db_path or get_db_path()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with get_db(target_path) as conn:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        _ensure_baseline_columns(conn)
        _apply_migrations(conn)
        _ensure_utc_insert_triggers(conn)
        conn.commit()


@contextmanager
def get_db(db_path: Optional[Path] = None):
    path = db_path or get_db_path()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
    finally:
        conn.close()
