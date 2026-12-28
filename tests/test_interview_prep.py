"""Interview preparation only reads synthetic data and uses isolated browser contexts."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import pytest
import typst
import yaml

from app import clock, evidence
from app.database import get_db, init_db
from app.main import app, FRONTEND_DIST
from app.services import cadence, interview, readiness, submission

ORIGIN = "http://127.0.0.1:8000"
BASE = "/api/pipeline/applications/app/"
HEADERS = {"Origin": ORIGIN, "X-DoorKnock-Action": "interview-prep"}
NOW = datetime(2026, 2, 4, 15, tzinfo=timezone.utc)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(clock, "SETTINGS_PATH", tmp_path / "timezone.json")
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)
    monkeypatch.setattr(cadence, "utc_now", lambda: NOW)
    monkeypatch.setattr(readiness, "PROFILE", tmp_path / "profile.yaml")
    monkeypatch.setattr(evidence, "DOORKNOCK_MASTER_EVIDENCE_YAML_PATH", tmp_path / "bank.yaml")
    monkeypatch.setattr(submission, "APPLICATIONS_DIR", tmp_path / "applications")
    monkeypatch.setattr(interview, "INTERVIEWS_DIR", tmp_path / "interviews")
    init_db()
    with get_db() as db:
        db.execute("""INSERT INTO jobs(id,company,title,status,job_description,analysis_json)
                      VALUES ('job','Example','Analyst','applied','Review SQL reports in Excel.',?)""",
                   (json.dumps({"technical_skills_required": ["SQL", "Excel", "MS Excel", "Python"]}),))
        db.execute("""INSERT INTO applications(id,job_id,current_stage,applied_date)
                      VALUES ('app','job','applied','2026-01-02')""")
        db.commit()
    local = TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 5010))
    try:
        yield local
    finally:
        local.close()


def record(client, kind="interview_scheduled", at="2026-02-01T14:00:00Z", **fields):
    payload = dict(event_type=kind, occurred_at=at)
    if kind == "interview_scheduled":
        payload.update(due_date="2026-02-06", interview_stage="team_match")
    return client.post(BASE + "cadence", json={**payload, **fields})


def get_prep(client, event, headers=HEADERS):
    return client.post(BASE + "interview-prep/" + event, headers=headers)


def snapshot():
    with get_db() as db:
        return tuple(tuple(map(tuple, db.execute("SELECT * FROM " + table))) for table in
                     ("jobs", "applications", "timeline_events", "contacts", "outreach_messages"))


def bank():
    source = dict(source_refs=["s"], status="confirmed")
    data = dict(schema_version=2, sources=[dict(id="s", kind="user_confirmation",
                description="Synthetic confirmation", confirmed_at="2026-01-02")],
                experiences=[], technical_skills={}, certifications={}, education=[],
                projects=[dict(id="demo", name="Example", evidence_class="coursework", **source, bullets=[
                    dict(id="one", text="Used SQL to validate sample totals.", **source),
                    dict(id="two", text="Used Excel for a private draft.", source_refs=["s"], status="pending_confirmation"),
                    dict(id="three", text="Python via blocked claim.", evidence_refs=["two"], **source)])])
    evidence.DOORKNOCK_MASTER_EVIDENCE_YAML_PATH.write_text(yaml.safe_dump(data))


def test_requires_active_local_record_and_read_only(client):
    assert get_prep(client, "missing").status_code == 409
    event = record(client).json()["recorded_event_id"]
    assert get_prep(client, event, {}).status_code == 403
    assert get_prep(client, event, {**HEADERS, "Origin": "https://example.invalid"}).status_code == 403
    assert client.post(BASE.replace("/app/", "/other/") + "interview-prep/" + event, headers=HEADERS).status_code == 409
    before = snapshot()
    response = get_prep(client, event)
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["interview"]["starts_at"] is None and data["interview"]["stage"] == "team_match"
    assert data["evidence"] == "missing" and data["resume"]["status"] == "unknown"
    assert data["progress"]["status"] == "empty" and not interview.INTERVIEWS_DIR.exists()
    assert [r["label"] for r in data["topics"]] == ["SQL", "Microsoft Excel", "Python"]
    assert not data["topics"][-1]["mentioned"]
    assert before == snapshot()


def test_reschedule_timezone_reply_cancellation_and_restore(client):
    first = record(client, interview_time="23:30", interview_timezone="America/Chicago").json()
    event = first["recorded_event_id"]
    assert first["interview"]["starts_at"] == "2026-02-07T05:30:00+00:00"
    clock.save_time_settings("America/New_York")
    assert get_prep(client, event).json()["interview"]["date"] == "2026-02-07"
    reply = record(client, "message_received", "2026-02-02T10:00:00Z").json()
    assert reply["interview"]["event_id"] == event and reply["due_date"] == "2026-02-07"
    new = record(client, at="2026-02-03T12:00:00Z", due_date="2026-02-10").json()
    assert new["interview"]["starts_at"] is None and get_prep(client, event).status_code == 409
    current = new["recorded_event_id"]
    assert record(client, "interview_cancelled", NOW.isoformat(), cancelled_interview_id=event).status_code == 400
    cancelled = record(client, "interview_cancelled", NOW.isoformat(), cancelled_interview_id=current).json()
    assert cancelled["kind"] == "record_review" and cancelled["current_stage"] == "team_match"
    assert get_prep(client, current).status_code == 409
    assert client.delete(BASE + "timeline/" + cancelled["recorded_event_id"]).is_success
    assert get_prep(client, current).is_success
    assert record(client, "interview_completed", NOW.isoformat(), interview_stage="team_match").is_success
    assert get_prep(client, current).status_code == 409


@pytest.mark.parametrize("fields", [
    dict(interview_time="09:00"), dict(interview_time="09:00", interview_timezone="UTC"),
    dict(interview_time="07:00", interview_timezone="America/Chicago", due_date="2026-02-01"),
    dict(interview_time="02:30", interview_timezone="America/Chicago", due_date="2026-03-08"),
    dict(interview_time="01:30", interview_timezone="America/Chicago", due_date="2026-11-01"),
    dict(interview_time="24:00", interview_timezone="America/Chicago")])
def test_invalid_times_leave_history_unchanged(client, fields):
    before = snapshot()
    assert record(client, **fields).status_code in (400, 422)
    assert before == snapshot()


def test_backfill_and_restored_cancellation_target_the_original_meeting(client):
    event = record(client).json()["recorded_event_id"]
    cancelled = record(client, "interview_cancelled", NOW.isoformat(), cancelled_interview_id=event).json()
    new = record(client, at="2026-02-03T10:00:00Z", due_date="2026-02-12").json()
    replacement = new["recorded_event_id"]
    assert new["interview"]["event_id"] == replacement
    path = BASE + "timeline/" + cancelled["recorded_event_id"]
    assert client.delete(path).is_success
    assert client.post(path + "/restore").is_success
    assert get_prep(client, replacement).is_success and get_prep(client, event).status_code == 409


def test_missing_data_external_resume_and_legacy_confirmation(client):
    record(client, "application_submitted", "2026-01-02T16:00:00Z", submitted_resume="external")
    event = record(client).json()["recorded_event_id"]
    evidence.DOORKNOCK_MASTER_EVIDENCE_YAML_PATH.write_text("projects: [{bullets: [{text: SQL draft}]}]")
    brief = get_prep(client, event).json()
    assert brief["evidence"] == "legacy" and brief["resume"]["status"] == "external"
    assert all(t["example"] is None for t in brief["topics"])
    evidence.DOORKNOCK_MASTER_EVIDENCE_YAML_PATH.write_text("invalid: [")
    with get_db() as db:
        db.execute("UPDATE jobs SET job_description=NULL, analysis_json='broken'")
        db.commit()
    brief = get_prep(client, event).json()
    assert not brief["topics"] and brief["evidence"] == "unavailable"


def test_keyword_boundaries_and_topic_key_survive_reordering(client):
    job = dict(analysis_json='{"technical_skills_required":["C","C++"]}', job_description="C# or C++")
    _, rows = interview._matches(job, "C++ and C#")
    assert not rows[0]["mentioned"] and not rows[0]["on_resume"]
    assert rows[1]["mentioned"] and rows[1]["on_resume"]
    job["analysis_json"] = '{"technical_skills_required":["C++","C"]}'
    assert interview._matches(job, "")[1][0]["key"] == rows[1]["key"]


@pytest.mark.parametrize("posting, expected", [
    ("Use Excel and PowerBI dashboards.", {"Microsoft Excel", "Power BI"}),
    ("We excelled at Power BI reporting and UAT.", {"Power BI", "User Acceptance Testing (UAT)"}),
    ("Query BigQuery and PostgreSQL.", {"Google BigQuery"}),
    ("Write SQL queries and MS Excel macros.", {"SQL", "Microsoft Excel"}),
])
def test_topics_distinguish_aliases_substrings_and_analysis_only(client, posting, expected):
    job = dict(analysis_json='{"technical_skills_required":["SQL","Python"]}', job_description=posting)
    _, topics = interview._matches(job, "")
    assert {row["label"] for row in topics if row["mentioned"]} == expected
    assert not next(row for row in topics if row["label"] == "Python")["mentioned"]


def test_resume_matches_submitted_version_only(client):
    bank()
    folder = submission.APPLICATIONS_DIR / "demo"
    versions = {"v001": "resume.pdf", "v002": "resume.pdf"}
    for version, name in versions.items():
        pdf = folder / "resume" / version / name
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(typst.compile(b"SQL" if version == "v001" else b"Python"))
        (pdf.parent / "workspace-metadata.json").write_text(json.dumps(dict(
            job_id="job", document_type="resume", version=version, success=True, publication_protocol="indexed-v1")))
    (folder / "workspace-metadata.json").write_text(json.dumps(dict(
        job_id="job", documents={"resume": {"committed_versions": versions}})))
    original = folder / "resume/v001/resume.pdf"
    digest = sha256(original.read_bytes()).hexdigest()
    assert record(client, "application_submitted", "2026-01-02T16:00:00Z", submitted_resume="v001:" + digest).is_success
    event = record(client).json()["recorded_event_id"]
    brief = get_prep(client, event).json()
    assert brief["resume"] == {"status": "verified", "version": "v001"}
    sql, excel, python = brief["topics"]
    assert sql["on_resume"] and not python["on_resume"]
    assert sql["example"]["confirmed"] and sql["example"]["scope"] == "coursework"
    assert not excel["example"] and not python["example"]
    assert "private draft" not in json.dumps(brief)
    original.write_bytes(typst.compile(b"Changed"))
    after = get_prep(client, event).json()
    assert after["resume"] == {"status": "unavailable", "version": "v001"}
    assert all(row["on_resume"] is None for row in after["topics"])


@pytest.mark.parametrize("canonical", [True, False])
def test_summary_is_job_bound_and_never_updated(client, canonical):
    event = record(client).json()["recorded_event_id"]
    suffix = sha256(b"job").hexdigest()[:6]
    directory = interview.INTERVIEWS_DIR / ("2026-01-02-demo-" + suffix if canonical else "job")
    directory.mkdir(parents=True)
    path = directory / "progress.yaml"
    summary = dict(job_id="job", updated_at=NOW.isoformat(), practiced_topics=["intro"],
                   strengths=["Clear example"], practice_needs=["State the result"], next_topics=["Follow-up"])
    for overrides in ({}, {"job_id": "other"}, {"transcript": "secret"}, {"next_topics": [7]}):
        content = yaml.safe_dump({**summary, **overrides})
        path.write_text(content)
        progress = get_prep(client, event).json()["progress"]
        assert progress["status"] == ("unavailable" if overrides else "ready")
        assert path.read_text() == content and "secret" not in str(progress)


@pytest.mark.skipif(not (FRONTEND_DIST / "index.html").exists(), reason="Build frontend first")
@pytest.mark.parametrize("width", [375, 1280])
def test_dashboard_interview_practice_read_only(client, width):
    bank()
    event = record(client, interview_time="10:30", interview_timezone="America/Chicago").json()["recorded_event_id"]
    before = snapshot()
    writes = []

    def intercept(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ORIGIN + "/"):
            return route.abort()
        if path == "/api/settings/time":
            return route.fulfill(json={"timezone": "America/Chicago", "available_timezones": ["America/Chicago"]})
        if req.method == "GET" and (path in ("/", "/api/pipeline/dashboard", "/api/jobs/saved",
                                             "/api/pipeline/kanban", "/api/jobs/job") or path.startswith("/assets/")):
            result = client.get(path)
        elif req.method == "POST" and path == BASE + "interview-prep/" + event:
            headers = {k: v for k, v in req.headers.items() if k in ("origin", "x-doorknock-action")}
            result = client.post(path, headers=headers)
        else:
            if req.method not in ("GET", "HEAD"):
                writes.append(path)
            return route.abort()
        route.fulfill(status=result.status_code, content_type=result.headers.get("content-type"), body=result.content)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 850})
            page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => {window.practiceRequest = text;}}
            });""")
            page.clock.set_fixed_time(NOW)
            page.route("**/*", intercept)
            page.set_default_timeout(5000)
            page.goto(ORIGIN + "/#dashboard")

            def button(name):
                return page.get_by_role("button", name=name, exact=True)

            plan = page.locator("section[aria-labelledby=daily-plan]")
            plan.get_by_text("Prepare for interview", exact=True).wait_for()
            assert "10:30 AM" in plan.inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            plan.get_by_role("button").first.click()
            button("Interview prep").click()
            page.get_by_text("10:30 AM", exact=False).first.wait_for()
            page.get_by_text("SQL · Confirmed example", exact=True).click()
            page.get_by_text("Used SQL to validate", exact=False).wait_for()
            page.get_by_label("Practice topic").select_option("2")
            page.get_by_text("How would you approach a task involving Python", exact=False).wait_for()
            button("Five-question mock").click()
            page.get_by_text("View request", exact=True).click()
            request = page.get_by_text("Use doorknock-interview", exact=False)
            assert "five-question mock" in request.inner_text()
            button("Copy practice request").click()
            page.get_by_text("Copied. Paste into DoorKnock chat.", exact=True).wait_for()
            mock_request = page.evaluate("window.practiceRequest")
            assert event in mock_request and "skip" in mock_request
            brief = interview.prepare("app", event)
            assert brief["job_id"] == "job" and brief["progress"]["status"] == "empty"
            # Simulate the chat writer after a mock. Only answered topics travel back.
            attempted = ["motivation", "SQL", None, "scenario", "closing"]
            summary = dict(job_id="job", updated_at=NOW.isoformat(),
                           practiced_topics=[topic for topic in attempted if topic],
                           strengths=["Explained a totals check"], practice_needs=["Clarify the impact"],
                           next_topics=["Discuss a discrepancy"])
            directory = interview.INTERVIEWS_DIR / ("2026-02-04-demo-analyst-" + sha256(b"job").hexdigest()[:6])
            directory.mkdir(parents=True)
            draft = directory / "draft.yaml"
            draft.write_text(yaml.safe_dump(summary))
            assert yaml.safe_load(draft.read_bytes()) == summary
            draft.replace(directory / "progress.yaml")
            button("Refresh prep").click()
            page.get_by_text("Explained a totals check", exact=False).wait_for()
            page.get_by_text("Discuss a discrepancy", exact=False).wait_for()
            assert "behavioral" not in interview.prepare("app", event)["progress"]["practiced_topics"]
            assert not writes and snapshot() == before
            button("Five-question mock").click()
            if not request.is_visible():
                page.get_by_text("View request", exact=True).click()
            assert "Example" not in request.inner_text() and "SQL" not in request.inner_text()
            button("One question").click()
            page.get_by_label("Practice topic").select_option("2")
            assert "Ask one interview question" in request.inner_text()
            assert "application app" in request.inner_text() and event in request.inner_text()
            assert sha256(b"python").hexdigest()[:16] in request.inner_text()
            button("Copy practice request").click()
            page.get_by_text("Copied. Paste into DoorKnock chat.", exact=True).wait_for()
            assert page.evaluate("window.practiceRequest") == request.inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            assert not writes and snapshot() == before
            button("Update progress").click()
            page.get_by_label("Confirmed interview date").fill("2026-02-09")
            page.get_by_label("Confirmed start time").fill("11:00")
            page.get_by_label("What happened?").select_option("interview_cancelled")
            page.get_by_text("Record only a confirmed cancellation.", exact=False).wait_for()
            page.get_by_label("What happened?").select_option("interview_scheduled")
            assert page.get_by_label("Confirmed start time").input_value() == ""
            button("Cancel").click()
            assert not writes and snapshot() == before
            button("Interview prep").click()
            button("Copy practice request").wait_for()
            record(client, at="2026-02-03T10:00:00Z", due_date="2026-02-08")
            button("Refresh prep").click()
            page.get_by_text("Interview changed.", exact=False).wait_for()
            assert not button("Copy practice request").count()
        finally:
            browser.close()
