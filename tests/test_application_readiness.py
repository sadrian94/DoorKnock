"""Local application preparation. No real browser, process, profile or saved jobs."""
import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.api import assistant
from app.database import get_db, init_db
from app.main import app
from app.services import readiness, submission


ROOT = "/api/jobs/demo"
ORIGIN = "http://127.0.0.1:8000"
HEADERS = {"Origin": ORIGIN, "X-DoorKnock-Action": "prepare"}


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "review.db"))
    monkeypatch.setattr(readiness, "PROFILE", tmp_path / "profile.yaml")
    monkeypatch.setattr(submission, "APPLICATIONS_DIR", tmp_path)
    monkeypatch.setattr(assistant, "_supported", lambda: True)
    monkeypatch.setattr(assistant, "_active", None)
    monkeypatch.setattr(assistant, "_open_console", Mock(return_value=Mock(poll=lambda: None)))
    init_db()
    readiness.PROFILE.write_text(json.dumps({
        "email": "sample@example.invalid", "phone": "sample-phone",
        "legal_first_name": "First", "legal_last_name": "Last",
        "application_answers": {
            "example": {"question": readiness.US_QUESTIONS["sponsorship"], "value": False,
                        "scope": "US", "status": "confirmed", "confirmed_on": "2025-01-01", "source": "user"},
        },
    }))
    with get_db() as db:
        db.execute("""INSERT INTO jobs(id,title,company,application_url)
                   VALUES ('demo','Role','Example','https://demo.invalid/job?id=25&utm_source=test')""")
        db.execute("INSERT INTO applications(id,job_id) VALUES ('app','demo')")
        db.commit()
    client = TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 5151))
    yield client
    client.close()


def test_review_is_read_only_and_redacted(local):
    original = readiness.PROFILE.read_bytes()
    result = local.get(ROOT + "/readiness")
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == {
        "profile": {"contact_gaps": [], "us_gaps": ["authorization"]}, "host": "demo.invalid",
        "submitted": False, "related_job_ids": [], "desktop": True,
    }
    assert readiness.PROFILE.read_bytes() == original
    assert local.get("/api/jobs/missing/readiness").status_code == 404
    assistant._open_console.assert_not_called()
    with get_db() as db:
        assert db.execute("SELECT current_stage FROM applications").fetchone()[0] == "saved"
        assert not db.execute("SELECT * FROM timeline_events").fetchall()


def test_related_submissions_use_real_events_or_dates_and_preserve_requisition(local):
    with get_db() as db:
        for key, suffix, applied in [
            ("matching", "?id=25&utm_medium=mail", None),
            ("date", "?id=25", "2025-02-12"),
            ("other", "?id=26", "2025-02-12"),
            ("fragment", "?id=25#other", "2025-02-12"),
            ("deleted", "?id=25", None),
            ("same-title", "?id=25", None),
        ]:
            db.execute("INSERT INTO jobs(id,title,company,job_url) VALUES (?,'Role','Example',?)",
                       (key, "https://demo.invalid/job" + suffix))
            db.execute("INSERT INTO applications(id,job_id,applied_date) VALUES (?,?,?)", (key, key, applied))
        for key in ["matching", "deleted", "app"]:
            metadata = json.dumps({"_deleted_at": "2025-03-05"}) if key == "deleted" else None
            db.execute("""INSERT INTO timeline_events(id,application_id,event_type,title,metadata)
                          VALUES (?,?,'application_submitted','Sent',?)""", (key, key, metadata))
        db.commit()
    result = local.get(ROOT + "/readiness").json()
    assert result["submitted"] is True
    assert result["related_job_ids"] == ["date", "matching"]


def test_missing_answers_conflicts_and_bad_profile(local):
    readiness.PROFILE.write_text(json.dumps({
        "email": "one@example.invalid",
        "application_answers": {"e": dict(question="Email", value="two@example.invalid", scope="global",
                                           status="confirmed", confirmed_on="2025-01-01", source="user")}}))
    with get_db() as db:
        db.execute("UPDATE jobs SET application_url='https://example.invalid:bad'")
        db.commit()
    result = local.get(ROOT + "/readiness").json()
    assert result["profile"]["contact_gaps"] == ["first_name", "last_name", "email", "phone"]
    assert result["host"] is None
    readiness.PROFILE.write_text("email: [malformed-private-marker")
    assert local.get(ROOT + "/readiness").json()["profile"] is None
    failure = local.post(ROOT + "/assistant", headers=HEADERS, json={"channel": "chrome"})
    assert failure.status_code == 409 and "private-marker" not in failure.text
    assistant._open_console.assert_not_called()


def test_only_a_local_deliberate_action_can_start(local, monkeypatch):
    for headers in [{}, {"Origin": ORIGIN}, {**HEADERS, "Origin": "https://other.invalid"},
                    {**HEADERS, "Host": "example.invalid"}]:
        assert local.post(ROOT + "/assistant", headers=headers, json={"channel": "chrome"}).status_code == 403
    for invalid in [{"channel": "other"}, {"url": "https://example.invalid"}, {"us_job": "yes"},
                    {"resume": "sample.pdf"}, {"context": "file"}, {"cover_letter": "v001:wrong"}]:
        assert local.post(ROOT + "/assistant", headers=HEADERS, json={"channel": "chrome", **invalid}).status_code == 422
    monkeypatch.setattr(assistant, "_supported", lambda: False)
    assert local.get(ROOT + "/readiness").json()["desktop"] is False
    assert local.post(ROOT + "/assistant", headers=HEADERS, json={"channel": "chrome"}).status_code == 501
    assistant._open_console.assert_not_called()


def test_launch_revalidates_selected_file_and_does_not_record_or_double_start(local, tmp_path):
    import typst
    folder = tmp_path / "sample/resume/v001"
    folder.mkdir(parents=True)
    pdf = folder / "test.pdf"
    pdf.write_bytes(typst.compile(b"Example"))
    (folder.parents[1] / "workspace-metadata.json").write_text(json.dumps({
        "job_id": "demo", "documents": {"resume": {"committed_versions": {"v001": pdf.name}}}}))
    (folder / "workspace-metadata.json").write_text(json.dumps({
        "job_id": "demo", "document_type": "resume", "version": "v001",
        "success": True, "publication_protocol": "indexed-v1"}))
    ref = "v001:" + submission.options("demo")["resume"][0]["sha256"]
    payload = {"channel": "msedge", "us_job": True, "resume": ref}
    original = pdf.read_bytes()
    pdf.write_bytes(typst.compile(b"Revision"))
    assert local.post(ROOT + "/assistant", headers=HEADERS, json=payload).status_code == 409
    assistant._open_console.assert_not_called()
    pdf.write_bytes(original)
    assert local.post(ROOT + "/assistant", headers=HEADERS, json=payload).status_code == 202
    assert local.post(ROOT + "/assistant", headers=HEADERS, json=payload).status_code == 409
    assistant._open_console.assert_called_once_with([
        "--job-id", "demo", "--channel", "msedge", "--country", "US", "--resume-ref", ref,
    ])
    assert not local.get(ROOT).json()["timeline"]
    assert local.get(ROOT).json()["application"]["current_stage"] == "saved"
