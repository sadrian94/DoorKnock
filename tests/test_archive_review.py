"""Record consistency actions run exclusively against synthetic, temporary data."""
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app import clock
from app.database import get_db, init_db
from app.main import FRONTEND_DIST, app
from app.services import readiness, submission

ORIGIN = "http://127.0.0.1:8000"
PATH = "/api/pipeline/archive-review"
DASH = "/api/pipeline/dashboard"
HEADERS = {"Origin": ORIGIN, "X-DoorKnock-Action": "archive-review"}


@pytest.fixture
def review(tmp_path, monkeypatch):
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "review.db"))
    monkeypatch.setattr(clock, "SETTINGS_PATH", tmp_path / "time.json")
    monkeypatch.setattr(readiness, "PROFILE", tmp_path / "profile.yaml")
    monkeypatch.setattr(submission, "APPLICATIONS_DIR", tmp_path / "applications")
    init_db()
    with get_db() as db:
        for key, status, stage, outcome in [
            ("a", "in_progress", "closed", "rejected"),
            ("b", "applied", "closed", "withdrawn"),
            ("missing", "archived", "closed", None),
            ("open", "archived", "applied", None),
            ("both", "ready", "closed", None),
        ]:
            db.execute("INSERT INTO jobs(id,company,title,status) VALUES (?, 'Example', ?, ?)",
                       (key, key, status))
            db.execute("""INSERT INTO applications(id,job_id,current_stage,outcome,applied_date)
                          VALUES (?,?,?,?,'2025-01-01')""", ("app-" + key, key, stage, outcome))
        db.execute("""INSERT INTO timeline_events(id,application_id,event_type,title,to_stage,occurred_at)
                      VALUES ('e','app-missing','stage_change','Closed','closed','2025-02-01')""")
        db.commit()
    client = TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 5000))
    yield client
    client.close()


def snapshot():
    with get_db() as db:
        return [[tuple(row) for row in db.execute("SELECT * FROM " + name + " ORDER BY rowid")]
                for name in ("applications", "timeline_events", "jobs", "archive_repairs")]


def report(client):
    return client.get(DASH).json()["analytics"]


def selection(client):
    return [{k: r[k] for k in ("application_id", "job_id", "status", "outcome",
                              "job_version", "application_version", "closed_on")}
            for r in report(client)["record_reviews"] if r["can_archive"]]


def test_review_and_undo_preserve_progress_and_dates(review):
    before = snapshot()
    data = report(review)
    rows = {r["job_id"]: r for r in data["record_reviews"]}
    assert rows["missing"]["closed_on"] == "2025-02-01"
    assert len(rows["both"]["issues"]) == 2
    items = selection(review)
    assert [r["job_id"] for r in items] == ["a", "b"]
    assert snapshot() == before
    saved = review.post(PATH, headers=HEADERS, json={"items": items}).json()
    assert saved["count"] == 2
    init_db()
    refreshed = report(review)
    assert refreshed["cohorts"] == data["cohorts"]
    assert refreshed["archive_undo"]["batch_id"] == saved["batch_id"]
    assert len(refreshed["record_reviews"]) == 3
    assert snapshot()[:2] == before[:2]
    assert review.post(PATH, headers=HEADERS, json={"items": items}).status_code == 409
    undo = PATH + "/" + saved["batch_id"] + "/undo"
    assert review.post(undo, headers=HEADERS).json()["count"] == 2
    assert report(review)["archive_undo"] is None
    assert [r["status"] for r in selection(review)] == ["in_progress", "applied"]
    assert snapshot()[:2] == before[:2]
    assert review.post(undo, headers=HEADERS).status_code == 409


@pytest.mark.parametrize("change", [
    "UPDATE applications SET current_stage='offer' WHERE job_id='b'",
    "UPDATE applications SET outcome=NULL WHERE job_id='b'",
    "UPDATE jobs SET updated_at='changed' WHERE id='b'",
    "UPDATE applications SET updated_at='changed' WHERE job_id='b'",
    "DELETE FROM jobs WHERE id='b'",
])
@pytest.mark.parametrize("undo", [False, True])
def test_no_partial_changes_on_stale_record(review, change, undo):
    items = selection(review)
    if undo:
        batch = review.post(PATH, headers=HEADERS, json={"items": items}).json()["batch_id"]
    with get_db() as db:
        db.execute(change)
        db.commit()
    before = snapshot()
    if undo:
        assert report(review)["archive_undo"] is None
        result = review.post(PATH + "/" + batch + "/undo", headers=HEADERS)
    else:
        result = review.post(PATH, headers=HEADERS, json={"items": items})
    assert result.status_code == 409
    assert snapshot() == before


def test_only_local_confirmed_unique_closed_jobs(review):
    before = snapshot()
    items = selection(review)
    for headers in ({}, {**HEADERS, "Origin": "https://elsewhere.invalid"}):
        assert review.post(PATH, headers=headers, json={"items": items}).status_code == 403
    for bad in ([items[0], items[0]], [{**items[0], "application_id": "app-b"}],
                [{**items[0], "outcome": "unknown"}], [{**items[0], "job_id": "open"}]):
        assert review.post(PATH, headers=HEADERS, json={"items": bad}).status_code == 409
    assert review.post(PATH, headers=HEADERS, json={"items": []}).status_code == 422
    assert snapshot() == before


def test_edited_closing_history_invalidates_preview(review):
    with get_db() as db:
        db.execute("""INSERT INTO timeline_events(id,application_id,event_type,title,occurred_at,metadata)
                      VALUES ('e2','app-b','stage_updated','Closed','2025-02-02','{"to_stage":"closed"}')""")
        db.commit()
    items = selection(review)
    assert items[1]["closed_on"] == "2025-02-02"
    with get_db() as db:
        db.execute("""UPDATE timeline_events SET metadata='{"to_stage":"closed","_deleted_at":"2025-02-03"}'
                      WHERE id='e2'""")
        db.commit()
    before = snapshot()
    assert review.post(PATH, headers=HEADERS, json={"items": items}).status_code == 409
    assert snapshot() == before


@pytest.fixture(params=[375, 1280])
def dashboard_page(review, request):
    if not (FRONTEND_DIST / "index.html").exists():
        pytest.skip("Build frontend first")

    def route_request(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ORIGIN + "/"):
            return route.abort()
        if path == "/api/settings/time":
            return route.fulfill(json={"timezone": "America/Chicago", "available_timezones": ["America/Chicago"]})
        if req.method == "GET" and (path in ("/", DASH, "/api/jobs/saved", "/api/pipeline/kanban",
                                             "/api/jobs/missing") or path.startswith("/assets/")):
            result = review.get(path)
        elif req.method == "POST" and (path == PATH or path.startswith(PATH + "/")):
            headers = {k: v for k, v in req.headers.items() if k in ("origin", "x-doorknock-action", "content-type")}
            result = review.post(path, content=req.post_data, headers=headers)
        else:
            return route.abort()
        route.fulfill(status=result.status_code, content_type=result.headers.get("content-type"), body=result.content)

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome", headless=True)
        except Exception as exc:
            if "not found" in str(exc).lower():
                pytest.skip("Chrome unavailable")
            raise
        try:
            page = browser.new_page(viewport={"width": request.param, "height": 820})
            page.route("**/*", route_request)
            page.set_default_timeout(5000)
            yield page
        finally:
            browser.close()


def test_review_preview_and_undo_in_browser(dashboard_page):
    page = dashboard_page
    before = snapshot()
    page.goto(ORIGIN + "/#dashboard")

    def button(label):
        return page.get_by_role("button", name=label, exact=True)

    button("Review records (5)").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_text("Last closure 2025-02-01", exact=False).wait_for()
    assert dialog.get_by_role("checkbox").count() == 0
    button("Ready to archive (2)").click()
    button("Select all").click()
    button("Preview changes (2)").click()
    assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
    assert snapshot() == before
    button("Back").click()
    button("Preview changes (2)").click()
    button("Confirm archive").click()
    button("Review records (3)").wait_for()
    page.reload()
    button("Undo last archive (2)").click()
    button("Restore previous statuses").click()
    button("Review records (5)").wait_for()
    assert snapshot()[:2] == before[:2]


def test_skill_alias_notes_require_explicit_resolution(dashboard_page):
    with get_db() as db:
        db.execute("""UPDATE jobs SET analysis_json='{"technical_skills_required":["Excel","Advanced Excel"]}'
                      WHERE id='a'""")
        db.execute("""UPDATE jobs SET analysis_json='{"technical_skills_required":["Microsoft Excel"]}'
                      WHERE id='b'""")
        db.commit()
    before = snapshot()
    page = dashboard_page
    page.goto(ORIGIN + "/#dashboard")
    key = "doorknock.shortlist.skills.v1"
    notes = [["excel", "gap"], ["microsoft excel", "evidence"], ["advanced excel", "missing"]]
    page.evaluate("([key, notes]) => localStorage.setItem(key, JSON.stringify(notes))", [key, notes])
    page.reload()
    page.get_by_text("Skill gaps", exact=False).first.click()
    page.get_by_label("Search skills").fill("MS Excel")
    page.get_by_text("Microsoft Excel · 2 postings", exact=True).wait_for()
    assert not page.get_by_label("Evidence for Advanced Excel").count()
    choice = page.get_by_label("Evidence for Microsoft Excel")
    assert choice.input_value() == "conflict"
    assert page.evaluate("k => JSON.parse(localStorage.getItem(k))", key) == notes
    choice.select_option("evidence")
    page.reload()
    page.get_by_text("Skill gaps", exact=False).first.click()
    assert choice.input_value() == "evidence"
    assert page.get_by_label("Evidence for Advanced Excel").input_value() == "missing"
    assert snapshot() == before
