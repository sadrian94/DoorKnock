"""Exercise the built shortlist through local ASGI requests and a fake analyzer."""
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
    with get_db() as conn:
        conn.execute("""INSERT INTO jobs
            (id,title,company,job_url,job_description,suitability_score,suitability_reason)
            VALUES ('demo','Analyst','Example','https://demo.invalid/jobs/1',
                    'Review synthetic reports and summarize operational metrics.',?,?)""",
                     (score, "Previous score" if score else None))
        if score is None:
            conn.execute("UPDATE jobs SET job_brief=job_description, job_description='See summary'")
        conn.execute("INSERT INTO applications (id,job_id,current_stage) VALUES ('app','demo','saved')")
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
        if request.method == "GET" and (path in ("/", "/api/jobs/demo", "/api/pipeline/dashboard")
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
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.route("**/*", intercept)
            page.goto(origin + "/#dashboard")
            panel = page.locator('section[aria-labelledby="shortlist-title"]')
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
