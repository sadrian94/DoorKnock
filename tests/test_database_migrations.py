import sqlite3

from app.database import SCHEMA_VERSION, UTC_TRIGGER_COLUMNS, get_db, init_db


def test_fresh_init_db_sets_schema_version_tables_and_triggers(tmp_path):
    db_path = tmp_path / "fresh.db"
    init_db(db_path)

    with get_db(db_path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        triggers = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
        }

    assert version == SCHEMA_VERSION
    assert set(UTC_TRIGGER_COLUMNS).issubset(tables)
    expected_triggers = {
        f"utc_insert_{table}_{column}"
        for table, columns in UTC_TRIGGER_COLUMNS.items()
        for column in columns
    }
    assert expected_triggers.issubset(triggers)


def test_init_db_is_idempotent(tmp_path):
    db_path = tmp_path / "idempotent.db"
    init_db(db_path)
    init_db(db_path)

    with get_db(db_path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_legacy_unversioned_db_upgrades_missing_columns_without_data_loss(tmp_path):
    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            PRAGMA user_version = 0;
            CREATE TABLE jobs (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL DEFAULT 'manual',
                source_job_id TEXT,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'saved'
            );
            INSERT INTO jobs (id, title, company) VALUES ('job-1', 'Data Analyst', 'Example Co');

            CREATE TABLE gmail_review_items (
                message_id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL,
                received_at TEXT NOT NULL,
                event_code TEXT NOT NULL,
                proposed_stage TEXT,
                reason_code TEXT NOT NULL,
                candidate_application_ids TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                resolved_at TEXT,
                created_at TEXT NOT NULL DEFAULT '2026-10-01 12:00:00'
            );
            INSERT INTO gmail_review_items (
                message_id, thread_id, received_at, event_code, reason_code, candidate_application_ids, status
            ) VALUES ('msg-1', 'thr-1', '2026-10-01T12:00:00Z', 'reply', 'match', '["app-1"]', 'dismissed');
            """
        )

    init_db(db_path)

    with get_db(db_path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        job_cols = {row["name"] for row in conn.execute("PRAGMA table_info(jobs)")}
        assert {"analysis_json", "company_recon_json", "company_recon_status"}.issubset(job_cols)
        review_cols = {row["name"] for row in conn.execute("PRAGMA table_info(gmail_review_items)")}
        assert "resolution_metadata" in review_cols

        job_row = conn.execute("SELECT id, title, company FROM jobs WHERE id = 'job-1'").fetchone()
        assert dict(job_row) == {"id": "job-1", "title": "Data Analyst", "company": "Example Co"}
        review_row = conn.execute("SELECT status FROM gmail_review_items WHERE message_id = 'msg-1'").fetchone()
        assert review_row["status"] == "dismissed"
