"""Guarded import duplicate review with synthetic data only."""
import pytest
from fastapi.testclient import TestClient

from app.database import get_db, init_db
from app.main import app
from app.services.discovery import Catalog

IMPORT = "/api/jobs/import"
URL = "https://demo.invalid/jobs/1?jobId=1234"
ROLE = {"company": "Example Co.", "title": "Data Analyst", "location": "Remote"}


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "discovery.db"))
    init_db()
    with get_db() as conn:
        conn.execute("""INSERT INTO jobs
          (id, company, title, location, job_url, application_url, status, job_description)
          VALUES ('older', 'Example Co.', 'Data Analyst', 'Remote', ?,
                  'https://apply.invalid/abc', 'archived', 'Internal fixture Python SQL')""", (URL,))
        conn.execute("""INSERT INTO applications (id, job_id, current_stage, notes)
                        VALUES ('app','older','closed','Private fixture')""")
        conn.execute("""INSERT INTO timeline_events (id,application_id,event_type,title,occurred_at)
                        VALUES ('event','app','application_submitted','Sent','2026-01-03T14:00:00Z')""")
        conn.commit()
    client = TestClient(app)
    yield client
    client.close()


def snapshot():
    with get_db() as conn:
        return [[tuple(row) for row in conn.execute('SELECT * FROM ' + table)]
                for table in ('jobs', 'applications', 'timeline_events')]


def test_catalog_explains_duplicate_signals_and_workday_tenants(catalog):
    with get_db() as conn:
        cat = Catalog(conn)
        assert cat.matches({"job_url": "https://apply.invalid/abc"})[0]["reasons"] == ["Shared application link"]
        assert cat.matches({"job_url": "https://demo.invalid/other?reqId=1234"})[0]["reasons"] == ["Matching requisition ID"]
        diff = cat.matches({"job_url": "https://other.invalid/a", "title": "DATA-analyst",
                            "company": "Example co", "location": "City"})
        assert "Different locations" in diff[0]["reasons"]
        cat.add("wd1", {"id": "wd1", "company": "Acme", "title": "Analyst",
                        "job_url": "https://one.wd5.myworkdayjobs.com/jobs/job/Old_R-12345"})
        assert cat.matches({"job_url": "https://one.wd5.myworkdayjobs.com/jobs/job/New_R-12345/apply"})[0]["id"] == "wd1"
        assert not cat.matches({"job_url": "https://two.wd5.myworkdayjobs.com/jobs/job/New_R-12345"})


def test_guard_blocks_save_and_recon_until_review_and_rechecks_new_matches(catalog):
    before = snapshot()
    draft = {**ROLE, "job_url": "https://new.invalid/1", "job_description": "New opening",
             "reviewed_matches": [], "run_recon": True}
    conflict = catalog.post(IMPORT, json=draft)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["matches"][0]["id"] == "older"
    assert snapshot() == before
    draft.update(reviewed_matches=conflict.json()["detail"]["matches"], run_recon=False)
    other = catalog.post(IMPORT, json={**draft, "job_url": "https://new.invalid/2"}).json()["job"]
    conflict = catalog.post(IMPORT, json=draft)
    assert conflict.status_code == 409
    draft["reviewed_matches"] = conflict.json()["detail"]["matches"]
    with get_db() as conn:
        conn.execute("UPDATE applications SET current_stage='applied',applied_date='2026-01-04' WHERE job_id=?",
                     (other["id"],))
        conn.commit()
    changed = catalog.post(IMPORT, json=draft)
    assert changed.status_code == 409
    draft["reviewed_matches"] = changed.json()["detail"]["matches"]
    new = catalog.post(IMPORT, json=draft).json()["job"]
    assert new["status"] == "saved" and new["id"] != "older"
    assert snapshot()[2] == before[2]


def test_same_url_reuses_history_without_recon_or_overwriting(catalog):
    before = snapshot()
    response = catalog.post(IMPORT, json={**ROLE, "job_url": URL + "&utm_medium=share",
                                         "job_description": "Changed", "reviewed_matches": [], "run_recon": True})
    assert response.json()["reused"] and response.json()["job"]["id"] == "older"
    assert snapshot() == before


def test_title_only_review_without_url_and_legacy_clients(catalog):
    payload = {**ROLE, "job_description": "Another listing"}
    assert catalog.post(IMPORT, json={**payload, "reviewed_matches": []}).status_code == 409
    assert catalog.post(IMPORT, json=payload).status_code == 200


def test_job_without_application_is_also_reused(catalog):
    with get_db() as conn:
        conn.execute("DELETE FROM applications")
        conn.commit()
    before = snapshot()
    reply = catalog.post(IMPORT, json={**ROLE, "job_url": URL, "job_description": "New",
                                       "reviewed_matches": []}).json()
    assert reply["reused"] and reply["application_id"] is None
    assert snapshot() == before
