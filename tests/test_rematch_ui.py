"""Exercise the built shortlist through local ASGI requests and a fake analyzer."""
from datetime import timedelta
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app import clock
from app.api import jobs
from app.database import get_db, init_db
from app.main import FRONTEND_DIST, app
from app.services import readiness, submission


@pytest.mark.skipif(not (FRONTEND_DIST / "index.html").exists(), reason="Build the frontend first")
@pytest.mark.parametrize("score,button", [(90, "Rematch Analysis"), (None, "Analyze Match")])
def test_shortlist_refresh_after_analysis(tmp_path, monkeypatch, score, button):
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "jobs.db"))
    monkeypatch.setattr(clock, "SETTINGS_PATH", tmp_path / "time.json")
    monkeypatch.setattr(readiness, "PROFILE", tmp_path / "profile.yaml")
    monkeypatch.setattr(submission, "APPLICATIONS_DIR", tmp_path / "applications")
    init_db()
    clock.save_time_settings("America/Chicago")
    today = clock.local_today()
    mature_day = today - timedelta(days=30)
    mature_day -= timedelta(days=(mature_day.weekday() + 1) % 7)
    with get_db() as conn:
        conn.execute("""INSERT INTO jobs
            (id,title,company,job_url,job_description,suitability_score,suitability_reason)
            VALUES ('demo','Analyst','Example','https://demo.invalid/jobs/1',
                    'Review synthetic reports and summarize operational metrics.',?,?)""",
                     (score, "Previous score" if score else None))
        if score is None:
            conn.execute("UPDATE jobs SET job_brief=job_description, job_description='See summary'")
        conn.execute("INSERT INTO applications (id,job_id,current_stage) VALUES ('app','demo','saved')")
        for key, day in [('recent', today), ('mature', mature_day)]:
            conn.execute("""INSERT INTO jobs(id,title,company,status,suitability_score,analysis_json)
                         VALUES (?,?,'Example','archived',91,'{"technical_skills_required":["SQL"]}')""", (key,key))
            conn.execute("""INSERT INTO applications(id,job_id,current_stage,outcome,applied_date)
                         VALUES (?,?,'closed','rejected',?)""", (key,key,day.isoformat()))
            conn.execute("""INSERT INTO timeline_events(id,application_id,event_type,title,to_stage,occurred_at,metadata)
                         VALUES (?,?,'stage_updated','Rejected','closed',?,'{"outcome":"rejected"}')""",
                         (key,key,day.isoformat()))
        conn.commit()

    async def analyze(**kwargs):
        assert kwargs["raw_text"].startswith("Review synthetic reports")
        return {"suitability_score": 82, "suitability_reason": "New score applied"}

    monkeypatch.setattr(jobs, "require_ai_client", lambda: object())
    monkeypatch.setattr(jobs, "analyze_job_posting", analyze)
    origin = "http://127.0.0.1:8000"
    client = TestClient(app, base_url=origin, client=("127.0.0.1", 5300))

    def intercept(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(origin + "/"):
            return route.abort()
        if path == "/api/settings/time":
            return route.fulfill(json={"timezone": "America/Chicago", "available_timezones": ["America/Chicago"]})
        if request.method == "GET" and (path in ("/", "/api/jobs/demo", "/api/jobs/mature", "/api/pipeline/dashboard")
                                        or path.startswith("/assets/")):
            result = client.get(path)
        elif request.method == "POST" and path == "/api/jobs/demo/rematch":
            result = client.post(path)
        else:
            return route.abort()
        route.fulfill(status=result.status_code, content_type=result.headers.get("content-type"),
                      body=result.content)

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome", headless=True)
        except Exception as exc:
            if "not found" in str(exc).lower():
                pytest.skip("Chrome unavailable")
            raise
        try:
            page = browser.new_page(viewport={"width": 375 if score is None else 1280, "height": 820})
            page.set_default_timeout(5000)
            page.route("**/*", intercept)
            page.goto(origin + "/#dashboard")
            panel = page.locator('section[aria-labelledby="shortlist-title"]')
            panel.get_by_text("Skill gaps", exact=False).first.click()
            panel.get_by_text("SQL · 2 postings").click()
            panel.get_by_text("Example · mature").click()
            page.get_by_text("Fit 91/100", exact=True).first.wait_for()
            page.get_by_role("button", name="Close job details").click()
            page.get_by_role("button", name="Confirmed rejection").click()
            page.get_by_role("dialog").get_by_text("recent · Example", exact=False).wait_for()
            page.get_by_role("button", name="Close workspace").click()
            table = page.locator('section[aria-labelledby="conversion-title"] table')
            table.get_by_text("0 / 2", exact=True).wait_for()
            page.get_by_label("Compare first 30 days only").check()
            table.get_by_text("0 / 1", exact=True).wait_for()
            page.get_by_text("Last 30 days", exact=True).click()
            assert page.get_by_label("Compare first 30 days only").is_disabled()
            assert not page.get_by_label("Compare first 30 days only").is_checked()
            assert not page.get_by_text("First 30 days after applying").count()
            assert not page.get_by_text("Interview results by submitted resume").count()
            page.get_by_role("button", name="Weekly review").click()
            page.get_by_text("Interview results by submitted resume").click()
            page.get_by_text("Unconfirmed resume", exact=False).first.wait_for()
            page.get_by_role("button", name="Close workspace").click()
            if score is None:
                panel.get_by_text("Needs review").first.click()
            panel.get_by_text("Analyst" if score is None else "Fit 90/100", exact=True).click()
            page.get_by_text("your full master evidence record").wait_for()
            page.get_by_role("button", name=button).click()
            page.get_by_text("New score applied").first.wait_for()
            page.get_by_role("button", name="Close job details").click()
            panel.get_by_text("Fit 82/100").wait_for()
        finally:
            browser.close()
            client.close()
