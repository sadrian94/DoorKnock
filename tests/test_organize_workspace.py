import hashlib
import json
import sqlite3
from pathlib import Path

from scripts import organize_workspace


def _seed_synthetic_db(db_path: Path) -> tuple[str, str]:
    job_hash_id = "job-hash-001"
    job_interview_id = "job-interview-002"
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE jobs (
                id TEXT PRIMARY KEY,
                source_job_id TEXT,
                company TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE applications (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                current_stage TEXT NOT NULL,
                outcome TEXT,
                applied_date TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE timeline_events (
                id TEXT PRIMARY KEY,
                application_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                to_stage TEXT,
                title TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT INTO jobs (id, source_job_id, company, title, created_at) VALUES (?, NULL, ?, ?, ?)",
            (job_hash_id, "Apex Global Logistics Inc", "Senior Operations Data Analyst", "2026-12-01T10:00:00Z"),
        )
        conn.execute(
            "INSERT INTO applications (id, job_id, current_stage, outcome, applied_date, created_at) VALUES (?, ?, ?, NULL, ?, ?)",
            ("app-1", job_hash_id, "applied", "2026-12-03", "2026-12-01T10:00:00Z"),
        )
        conn.execute(
            "INSERT INTO jobs (id, source_job_id, company, title, created_at) VALUES (?, NULL, ?, ?, ?)",
            (job_interview_id, "Northstar Freight", "BI Analyst", "2026-11-10T09:00:00Z"),
        )
        conn.execute(
            "INSERT INTO applications (id, job_id, current_stage, outcome, applied_date, created_at) VALUES (?, ?, ?, 'rejected', ?, ?)",
            ("app-2", job_interview_id, "closed", "2026-11-12", "2026-11-10T09:00:00Z"),
        )
        conn.execute(
            "INSERT INTO timeline_events (id, application_id, event_type, to_stage, title, occurred_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("ev-1", "app-2", "interview_scheduled", "technical_interview", "Technical interview scheduled", "2026-11-18T14:00:00Z"),
        )
        conn.commit()
    return job_hash_id, job_interview_id


def test_organize_workspace_dry_run_and_apply(tmp_path):
    workspace = tmp_path / "workspace"
    (workspace / "master_resume").mkdir(parents=True)
    (workspace / "master_resume" / "master_evidence.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    (workspace / "profile.yaml").write_text("full_name: Alex Taylor\n", encoding="utf-8")
    (workspace / ".test_compile").mkdir()
    (workspace / ".test_compile" / "scratch.txt").write_text("temp", encoding="utf-8")
    (workspace / "authored_resume_apex_v001.json").write_text("{}", encoding="utf-8")
    (workspace / "legacy_notes.txt").write_text("old", encoding="utf-8")

    db_path = tmp_path / "jobs.db"
    job_hash_id, job_interview_id = _seed_synthetic_db(db_path)

    apps_dir = workspace / "applications"
    apps_dir.mkdir()
    hash_dirname = f"application-{hashlib.sha256(job_hash_id.encode('utf-8')).hexdigest()}"
    hash_dir = apps_dir / hash_dirname
    hash_dir.mkdir()
    (hash_dir / "workspace-metadata.json").write_text(json.dumps({"job_id": job_hash_id}), encoding="utf-8")

    interview_app_dir = apps_dir / job_interview_id
    interview_app_dir.mkdir()
    (interview_app_dir / "workspace-metadata.json").write_text(json.dumps({"job_id": job_interview_id}), encoding="utf-8")
    (interview_app_dir / "interview_prep.md").write_text("# Prep\n", encoding="utf-8")
    (interview_app_dir / "Interview").mkdir()
    (interview_app_dir / "Interview" / "Quick_Reference.pdf").write_bytes(b"%PDF-1.4 sample")

    agent_work = apps_dir / "apex-1234-agent-work"
    agent_work.mkdir()
    (apps_dir / ".test-stage").mkdir()

    # Dry-run must leave the workspace completely untouched.
    assert organize_workspace.main(["--workspace", str(workspace), "--db", str(db_path), "--dry-run"]) == 0
    assert (workspace / "master_resume").is_dir()
    assert not (workspace / "master_evidence").exists()
    assert hash_dir.is_dir()
    assert (workspace / ".test_compile").is_dir()
    assert not (workspace / "interviews").exists()

    # Apply executes all renames, archives, deletes, and interview extraction.
    assert organize_workspace.main(["--workspace", str(workspace), "--db", str(db_path), "--apply"]) == 0
    assert not (workspace / "master_resume").exists()
    assert (workspace / "master_evidence" / "master_evidence.yaml").is_file()
    assert not (workspace / ".test_compile").exists()
    assert (workspace / "_archive" / "authored-drafts" / "authored_resume_apex_v001.json").is_file()
    assert (workspace / "_archive" / "legacy-root" / "legacy_notes.txt").is_file()
    assert (workspace / "_archive" / "agent-work" / "apex-1234-agent-work").is_dir()
    assert not (apps_dir / ".test-stage").exists()

    expected_hash_short = hashlib.sha256(job_hash_id.encode("utf-8")).hexdigest()[:6]
    renamed_hash = apps_dir / f"2026-12-03-apex-global-logistic-senior-operations-data-a-{expected_hash_short}"
    assert renamed_hash.is_dir()
    assert not hash_dir.exists()

    expected_iv_short = hashlib.sha256(job_interview_id.encode("utf-8")).hexdigest()[:6]
    iv_dirname = f"2026-11-12-northstar-freight-bi-analyst-{expected_iv_short}"
    assert (apps_dir / iv_dirname).is_dir()
    assert (workspace / "interviews" / iv_dirname / "notes.md").is_file()
    assert (workspace / "interviews" / iv_dirname / "interview_prep.md").is_file()
    assert (workspace / "interviews" / iv_dirname / "Quick_Reference.pdf").is_file()
    notes_text = (workspace / "interviews" / iv_dirname / "notes.md").read_text(encoding="utf-8")
    assert "Northstar Freight" in notes_text
    assert "Technical interview scheduled" in notes_text
