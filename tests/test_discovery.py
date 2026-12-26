"""Local discovery and guarded import with synthetic data only."""
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app.database import get_db, init_db
from app.main import FRONTEND_DIST, app

DISCOVER = "/api/jobs/discovery"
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


def test_local_search_across_closed_history_and_descriptions(catalog):
    before = snapshot()
    data = catalog.post(DISCOVER, json={"query": "python EXAMPLE sql", "stage": "closed"}).json()
    assert data["total"] == 1
    assert data["results"][0]["applied_date"] == "2026-01-03"
    assert "Private fixture" not in str(data) and "Internal fixture" not in str(data)
    assert catalog.post(DISCOVER, json={"query": "Private fixture"}).json()["total"] == 0
    assert catalog.post(DISCOVER, json={"stage": "saved"}).json()["total"] == 0
    assert snapshot() == before


def test_comparison_is_read_only_and_explains_matches(catalog):
    before = snapshot()
    rows = [
        {"job_url": URL + "&utm_source=feed"},
        {"job_url": "https://apply.invalid/abc"},
        {"job_url": "https://demo.invalid/other?reqId=1234"},
        {"job_url": "https://other.invalid/a", "title": "DATA-analyst", "company": "Example co",
         "location": "City"},
        {"job_url": "https://other.invalid/b?jobId=1234"},
        {"job_url": "https://other.invalid/b?jobId=1234&utm_campaign=jobs"},
        {"job_url": "https://other.invalid/b?jobId=4567"},
        {"job_url": "https://example.invalid/#one"},
        {"job_url": "https://example.invalid/#two"},
        {"job_url": "https://name:password@invalid.example/"},
        {"job_url": "file:///example"},
    ]
    result = catalog.post(DISCOVER, json={"listings": rows}).json()["results"]
    assert [r["status"] for r in result] == [
        "existing", "review", "review", "review", "new", "repeated", "new", "new", "new", "invalid", "invalid"]
    assert result[0]["matches"][0]["stage"] == "closed"
    assert result[1]["matches"][0]["reasons"] == ["Shared application link"]
    assert result[2]["matches"][0]["reasons"] == ["Matching requisition ID"]
    assert "Different locations" in result[3]["matches"][0]["reasons"]
    assert result[5]["matches"][0]["line"] == 5
    assert "password" not in str(result)
    assert snapshot() == before


def test_workday_slug_changes_are_review_only_and_tenant_scoped(catalog):
    rows = [{"job_url": "https://" + path} for path in (
        "one.wd5.myworkdayjobs.com/jobs/job/Old_R-12345",
        "one.wd5.myworkdayjobs.com/jobs/job/New_R-12345/apply",
        "two.wd5.myworkdayjobs.com/jobs/job/New_R-12345",
    )]
    results = catalog.post(DISCOVER, json={"listings": rows}).json()["results"]
    assert [item["status"] for item in results] == ["new", "review", "new"]


@pytest.mark.parametrize("body", [{"listings": []}, {"listings": [{"job_url": URL}] * 51},
                                  {"offset": -1}, {"query": "x" * 301}])
def test_invalid_input(catalog, body):
    assert catalog.post(DISCOVER, json=body).status_code == 422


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
    matches = catalog.post(DISCOVER, json={"duplicates_only": True, "stage": "closed"}).json()
    assert matches["total"] == 1
    assert matches["results"][0]["related_count"] == 2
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


def test_pagination_does_not_repeat_tied_records(catalog):
    with get_db() as conn:
        conn.executemany("INSERT INTO jobs(id,company,title,created_at) VALUES (?, 'Demo', ?, '2026-01-01')",
                         [(str(i), f"Position {i}") for i in range(23)])
        conn.commit()
    first, second = [catalog.post(DISCOVER, json={"query": "Demo", "offset": i}).json() for i in (0, 20)]
    assert first["total"] == 23
    assert len({r["id"] for r in first["results"] + second["results"]}) == 23
    assert len(second["results"]) == 3


@pytest.mark.skipif(not (FRONTEND_DIST / "index.html").exists(), reason="Build the frontend first")
@pytest.mark.parametrize("width", [375, 1280])
def test_local_review_from_paste_to_guarded_save(catalog, width):
    origin = "http://127.0.0.1:8000"
    before = snapshot()
    posted = []

    def intercept(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(origin + "/"):
            return route.abort()
        if path == "/api/settings/time":
            return route.fulfill(json={"timezone": "America/Chicago", "available_timezones": ["America/Chicago"]})
        if req.method == "GET" and (path in ("/", "/api/jobs/saved", "/api/pipeline/kanban")
                                    or path.startswith("/assets/")):
            response = catalog.get(path)
        elif req.method == "POST" and path in (DISCOVER, IMPORT):
            posted.append(path)
            response = catalog.post(path, json=req.post_data_json)
        else:
            return route.abort()
        route.fulfill(status=response.status_code, content_type=response.headers.get("content-type"),
                      body=response.content)

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome", headless=True)
        except Exception as exc:
            if "not found" in str(exc).lower():
                pytest.skip("Chrome unavailable")
            raise
        try:
            page = browser.new_page(viewport={"width": width, "height": 800})
            page.route("**/*", intercept)
            page.set_default_timeout(5000)
            page.goto(origin + "/#saved")
            page.get_by_text("Job discovery", exact=True).click()
            page.get_by_label("Search all job descriptions").fill("python")
            page.get_by_role("button", name="Search all jobs").click()
            page.get_by_text("Remote · closed · Applied 2026-01-03").wait_for()
            page.get_by_role("button", name="Check new links").click()
            page.get_by_label("New listings").fill(
                URL + "\nhttps://new.invalid/jobs/2\tData Analyst\tExample Co.\tCity")
            page.get_by_role("button", name="Compare links").click()
            page.get_by_text("2. Check details").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.get_by_role("button", name="Prepare import").click()
            page.get_by_role("button", name="Save locally without AI").click()
            page.get_by_text("Review possible duplicates").wait_for()
            assert snapshot() == before
            page.get_by_role("button", name="Back to draft").click()
            page.get_by_role("button", name="Save locally without AI").click()
            page.get_by_role("button", name="Save as separate job").click()
            page.get_by_text("2. Already tracked").wait_for()
            assert posted.count(IMPORT) == 3
            assert len(snapshot()[0]) == 2
            assert snapshot()[2] == before[2]
        finally:
            browser.close()
