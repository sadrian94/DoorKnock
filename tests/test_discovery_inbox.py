"""Isolated discovery integration tests. No real search, browser storage or application data."""
import asyncio
import json
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app import clock
from app.database import get_db, init_db
from app.main import app, FRONTEND_DIST
from app.services import discovery_inbox as inbox, job_sources as sources
from app.services import discovery_review as review
from scripts import hiringcafe_inbox as bridge
from scripts import discover
from scripts.daily_plan import read_plan
from app.config import get_db_path
from app.services.discovery import board_identity

ORIGIN = "http://127.0.0.1:8000"
BASE = "/api/discovery/"
HEADERS = {"Origin": ORIGIN, "X-DoorKnock-Action": "discovery"}
BOARDS = [{"key": provider + ":demo", "company": company, "industry": "Tech"}
          for provider, company in [("greenhouse", "Alpha"), ("lever", "Beta"), ("ashby", "Gamma")]]
PREFS = {"boards": BOARDS, "prompt": "Analyst openings", "daily": True}
TODAY = datetime(2026, 1, 9, 10, tzinfo=timezone.utc)
HC_LINK = "https://hiringcafe.com/job/sample?utm_source=chatgpt"


def gh(key, title="Data Analyst"):
    return {"title": title, "location": {"name": "Example City"}, "absolute_url":
            f"https://job-boards.greenhouse.io/demo/jobs/{key}"}


@pytest.fixture
def sources_api(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "PROFILE", tmp_path / "profile.yaml")
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "inbox.db"))
    monkeypatch.setattr(clock, "SETTINGS_PATH", tmp_path / "time.json")
    monkeypatch.setattr(clock, "utc_now", lambda: TODAY)
    monkeypatch.setattr(clock, "local_now", lambda: TODAY)
    init_db()
    requests = []
    feeds = {
        "boards-api.greenhouse.io": {"jobs": [gh(1), gh(2, "Senior Analyst")]},
        "api.lever.co": [{"text": "Analyst", "hostedUrl": "https://jobs.lever.co/demo/abc",
                          "descriptionPlain": "A role involving analysis and verification.",
                          "lists": [{"text": "Role", "content": "<li>Reporting</li>"}],
                          "workplaceType": "remote", "categories": {"location": "Example City"},
                          "salaryRange": {"currency": "USD", "interval": "per-year", "min": 60_000, "max": 80_000}}],
        "api.ashbyhq.com": {"jobs": [
            {"isListed": False, "title": "Secret"},
            {"title": "Analyst", "isListed": True, "jobUrl": "https://jobs.ashbyhq.com/demo/123",
             "workplaceType": "OnSite", "location": "Another City",
             "compensation": {"summaryComponents": [
                 {"compensationType": "Salary", "interval": "1 YEAR", "currencyCode": "USD",
                  "minValue": 40_000, "maxValue": 50_000}]}}]},
    }

    async def fake(url, payload=None):
        requests.append((url, payload))
        if payload:
            assert url == "https://hiringcafe.com/api/chatgpt/mcp"
            job = {"company": "Example", "title": "Analyst", "id": "a", "location": "Example City",
                   "workplaceType": "Onsite"}
            result = {"jobs": [job], "count": 1, "search_request": {"search": "Analyst"}, "suggested_filters": [],
                      "search_summary": "Sample", "total_matches": None}
            if payload["id"] == 2:
                job["applyUrl"] = HC_LINK
            return {"id": payload["id"], "result": {"structuredContent": result}}
        result = feeds[urlsplit(url).hostname]
        if result is None:
            raise TimeoutError
        return result

    monkeypatch.setattr(sources, "_request", fake)
    client = TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 5000), headers=HEADERS)
    yield client, feeds, requests
    client.close()


def configure(client, preferences=PREFS, version=0):
    return client.post(BASE + "settings", json={"revision": version, "search": preferences})


def run(client, kind="boards", version=1):
    response = client.post(BASE + "run", json={"kind": kind, "revision": version})
    assert response.status_code == 200
    return response.json()


def test_local_boundary_and_empty_default(sources_api):
    client, _, requests = sources_api
    assert not asyncio.run(inbox.run())
    assert client.post(BASE + "inbox").json()["items"] == []
    for header in ({"origin": "https://example.invalid"}, {"host": "elsewhere.invalid"},
                   {"x-doorknock-action": "other"}):
        assert client.post(BASE + "inbox", headers=header).status_code == 403
    assert TestClient(app, base_url=ORIGIN, headers=HEADERS).post(BASE + "inbox").status_code == 403
    assert configure(client).status_code == 200
    assert configure(client, {"daily": False}).status_code == 409
    assert client.post(BASE + "run", json={"kind": "boards", "revision": 0}).status_code == 409
    assert not requests


@pytest.mark.parametrize("bad", ["lever:../admin", "ashby:demo?foo", "https://test.invalid",
                                 "greenhouse:a@localhost", "other:demo", "lever:demo/another"])
def test_board_keys_are_not_urls(sources_api, bad):
    client, _, requests = sources_api
    assert configure(client, {"boards": [{"key": bad, "company": "Demo"}]}).status_code == 422
    assert not requests


def test_daily_once_catch_up_and_no_automatic_hiringcafe(sources_api, monkeypatch):
    client, feeds, requests = sources_api
    configure(client)
    monkeypatch.setattr(clock, "local_now", lambda: TODAY.replace(hour=7))
    assert not asyncio.run(inbox.run())
    monkeypatch.setattr(clock, "local_now", lambda: TODAY)
    assert asyncio.run(inbox.run())
    assert not asyncio.run(inbox.run())
    assert len(requests) == 3 and all(body is None for _, body in requests)
    assert all("demo" in url and "Analyst" not in url for url, _ in requests)
    items = inbox.inbox()["items"]
    assert len(items) == 4
    beta = next(r for r in items if r["company"] == "Beta")
    assert beta["maximum"] == 80000 and "Reporting" in beta["description"]
    assert next(r for r in items if r["company"] == "Gamma")["maximum"] == 50000
    init_db()
    assert not asyncio.run(inbox.run())
    monkeypatch.setattr(clock, "local_now", lambda: TODAY + timedelta(days=1))
    feeds["boards-api.greenhouse.io"] = {"jobs": []}
    feeds["api.lever.co"] = None
    assert asyncio.run(inbox.run())
    result = inbox.inbox()
    assert len(result["items"]) == 2
    assert result["items"][-1]["stale"] and result["items"][-1]["company"] == "Beta"
    assert len(requests) == 6
    with get_db() as db:
        assert db.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM applications").fetchone()[0] == 0


def test_headless_due_check_and_read_only_recommendations(sources_api):
    client, _, requests = sources_api
    assert not asyncio.run(discover.run_due())["ran"] and not requests
    assert configure(client).json()["summary"]["pending_boards"] == 3
    first = asyncio.run(discover.run_due())
    assert first["ran"] and first["new_today"] == 4 and not first["pending_boards"]
    assert not asyncio.run(discover.run_due())["ran"]
    with get_db() as db:
        before = list(db.iterdump())
        report = read_plan(get_db_path())["discovery"]
        assert report["daily"] and report["picks"] == len(report["recommendations"]) == 4
        assert not any("description" in item or "requirements" in item for item in report["recommendations"])
        assert list(db.iterdump()) == before
        assert len(requests) == 3 and all(payload is None for _, payload in requests)


def test_public_probe_uses_generic_inputs_without_saving(sources_api):
    client, _, requests = sources_api
    configure(client, dict(PREFS, prompt="Private placeholder"))
    with get_db() as db:
        before = list(db.iterdump())
        result = asyncio.run(discover.probe())
        assert len(result) == 4 and all(item["listings"] for item in result.values())
        assert "Private placeholder" not in str(requests)
        assert before == list(db.iterdump())


def test_retry_only_failed_employer_and_keep_daily_claim(sources_api):
    client, feeds, requests = sources_api
    configure(client)
    run(client)
    lever = feeds["api.lever.co"]
    feeds["api.lever.co"] = None
    result = run(client)
    assert result["summary"]["failed_boards"] == 1 and result["summary"]["new_today"] == 3
    assert all(not item["stale"] for item in inbox.inbox(view="new")["items"])
    requests.clear()
    feeds["api.lever.co"] = lever
    assert not run(client, "retry")["summary"]["failed_boards"]
    assert client.post(BASE + "run", json={"revision": 1, "kind": "retry"}).status_code == 409
    assert not asyncio.run(inbox.run())
    assert len(requests) == 1 and urlsplit(requests[0][0]).hostname == "api.lever.co"


def test_tab_counts_always_refer_to_active_leads(sources_api):
    client, _, _ = sources_api
    configure(client)
    inbox.decision(run(client)["items"][0]["key"], True)
    active = inbox.inbox()
    assert active["summary"]["picks"] == active["summary"]["new_today"] == 3
    hidden = inbox.inbox(dismissed=True)
    assert hidden["total"] == 1 and not hidden["items"][0]["pick"]
    assert hidden["summary"] == active["summary"]


def test_aliases_keep_dismissal_and_first_day_through_refresh(sources_api, monkeypatch):
    client, feeds, _ = sources_api
    configure(client, {"boards": BOARDS[:1]})
    feed = feeds["boards-api.greenhouse.io"]
    original = gh(101)
    alias = dict(original, absolute_url="https://boards.greenhouse.io/demo/jobs/101?gh_src=demo")
    feed["jobs"] = [original]
    inbox.decision(run(client)["items"][0]["key"], True)
    tomorrow = TODAY + timedelta(days=1)
    monkeypatch.setattr(clock, "local_now", lambda: tomorrow)
    monkeypatch.setattr(clock, "utc_now", lambda: tomorrow)
    feed["jobs"] = [alias, gh(102)]
    assert run(client)["counts"]["dismissed"] == 1
    inbox.decision(inbox.inbox(dismissed=True)["items"][0]["key"], False)
    feed["jobs"].append(original)
    result = run(client)
    assert result["total"] == 2 and result["summary"]["new_today"] == 1
    assert client.post(BASE + "inbox?view=new").json()["items"][0]["job_url"] == gh(102)["absolute_url"]
    assert client.post(BASE + "inbox?view=invalid").status_code == 422
    with get_db() as db:
        db.execute("INSERT INTO jobs(id,company,title,status,job_url) VALUES ('saved','Other','Role','saved',?)",
                   (original["absolute_url"],))
        db.commit()
    assert inbox.inbox()["counts"]["tracked"] == 1


def test_board_identity_requires_tenant_and_unambiguous_path():
    for host in ("jobs.lever.co", "jobs.ashbyhq.com"):
        url = "https://" + host + "/demo/00000000-0000-4000-8000-000000000001"
        assert board_identity(url) and board_identity(url) == board_identity(url + "/apply")
        assert board_identity(url) != board_identity(url.replace("/demo/", "/other/"))
        assert board_identity(url + "?jobid=other") is None
        assert board_identity(url + "#second") is None
        assert board_identity("https://" + host + "/demo") is None


def test_lock_and_cancellation(sources_api, monkeypatch):
    client, _, _ = sources_api
    configure(client)
    start = asyncio.Event()

    async def slow(*_):
        start.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(sources, "snapshot", slow)

    async def racing():
        first = asyncio.create_task(inbox.run("boards", 1))
        await start.wait()
        assert inbox.inbox()["running"]
        with pytest.raises(inbox.Conflict):
            await inbox.run("boards", 1)
        with pytest.raises(inbox.Conflict):
            inbox.configure(inbox.Search(), 1)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert not inbox.inbox()["running"]

    asyncio.run(racing())


def test_hiringcafe_only_sends_explicit_prompt_and_result_context(sources_api):
    client, _, requests = sources_api
    configure(client, {**PREFS, "exclude": "Executive", "locations": "Example City"})
    data = run(client, "hiringcafe")
    assert data["items"][0]["job_url"] == HC_LINK
    assert len(requests) == 2
    assert requests[0][1]["params"] == {"name": "search_hiringcafe_jobs",
                                         "arguments": {"prompt": PREFS["prompt"], "limit": 20}}
    assert requests[1][1]["params"] == {"name": "render_hiringcafe_job_results",
                                         "arguments": {"job_ids": ["a"], "search_request": {"search": "Analyst"},
                                                       "suggested_filters": [], "search_summary": "Sample"}}
    assert configure(client, {**PREFS, "prompt": "Other role"}, 1).json()["items"] == []
    assert len(requests) == 2


def test_history_matching_dismiss_restore_and_board_removal(sources_api):
    client, feeds, _ = sources_api
    feeds["boards-api.greenhouse.io"]["jobs"].append(gh(2, "Senior Analyst"))
    with get_db() as db:
        db.execute("""INSERT INTO jobs(id,company,title,status,job_url) VALUES('old','Alpha','Senior Analyst',
                      'archived',?)""", (gh(1)["absolute_url"] + "?utm_source=email",))
        db.execute("""INSERT INTO applications(id,job_id,current_stage,applied_date)
                      VALUES('past','old','closed','2024-01-10')""")
        db.commit()
    assert inbox.inbox()["suggestions"][0]["key"] == "greenhouse:demo"
    configure(client)
    data = run(client)
    assert data["counts"]["tracked"] == 1 and data["counts"]["active"] == 3
    lead = next(r for r in data["items"] if r["company"] == "Alpha")
    assert lead["matches"][0]["applied_date"] == "2024-01-10"
    decision = {"key": lead["key"], "dismiss": True}
    assert client.post(BASE + "decision", json=decision).is_success
    assert run(client)["counts"]["dismissed"] == 1
    assert client.post(BASE + "inbox?dismissed=true").json()["items"][0]["key"] == lead["key"]
    assert client.post(BASE + "decision", json={**decision, "dismiss": False}).is_success
    assert inbox.inbox()["counts"]["active"] == 3
    assert configure(client, {"boards": BOARDS[1:]}, 1).json()["counts"]["active"] == 2
    assert client.post(BASE + "decision", json=decision).status_code == 409


def test_local_filters_without_refetch_and_employer_tie_break(sources_api):
    client, feeds, requests = sources_api
    configure(client)
    run(client)
    settings = {**PREFS, "titles": "Analyst, Developer", "locations": "Example City", "exclude": "senior",
                "industries": "Tech", "modes": "remote", "minimum": 70000}
    items = configure(client, settings, 1).json()["items"]
    assert [r["company"] for r in items] == ["Beta", "Alpha"]
    assert "Check work mode, annual USD pay" in items[-1]["reasons"]
    assert configure(client, {**PREFS, "minimum": 90000}, 2).json()["counts"]["active"] == 2
    assert len(requests) == 3
    configure(client, {**PREFS, "personalize": True}, 3)
    inbox.decision(gh(1)["absolute_url"], True)
    assert inbox.inbox()["items"][-1]["reasons"] == ["More dismissals at this employer"]
    feeds["boards-api.greenhouse.io"] = {"jobs": [gh(i) for i in range(40)]}
    assert len(run(client, version=4)["items"]) == 20
    assert len(inbox.inbox(offset=40)["items"]) == 1


def test_invalid_and_partial_responses_keep_last_success(sources_api):
    client, feeds, _ = sources_api
    configure(client)
    run(client)
    feeds["boards-api.greenhouse.io"] = {"meta": {"total": 3}, "jobs": [gh(2)]}
    feeds["api.lever.co"][0]["hostedUrl"] = "javascript:alert(1)"
    feeds["api.ashbyhq.com"] = None
    result = run(client)
    assert len(result["items"]) == 4 and all(r["stale"] for r in result["items"])
    assert all(s["error"] for s in result["checks"])
    feeds["boards-api.greenhouse.io"] = {"jobs": [gh(3)]}
    recovered = run(client)
    assert len(recovered["items"]) == 3
    assert recovered["items"][0]["job_url"] == gh(3)["absolute_url"]
    assert recovered["items"][0]["pick"] and not recovered["items"][0]["stale"]
    assert all(r["stale"] and not r["pick"] for r in recovered["items"][1:])


def test_clear_orphaned_feedback_and_missing_listed_status(sources_api):
    client, feeds, _ = sources_api
    configure(client)
    run(client)
    del feeds["api.ashbyhq.com"]["jobs"][1]["isListed"]
    assert run(client)["items"][-1]["stale"]
    inbox.decision(gh(1)["absolute_url"], True)
    prefs = configure(client, {}, 1).json()
    assert prefs["feedback"] == 1 and not prefs["items"]
    token = {"revision": 2, "feedback_version": prefs["feedback_version"]}
    assert client.post(BASE + "clear-dismissals", json={**token, "count": 2}).status_code == 409
    assert client.post(BASE + "clear-dismissals", json={**token, "count": 1}).json()["feedback"] == 0


def test_source_formats_and_board_inference():
    assert sources.board_key("https://boards.greenhouse.io/embed/job_board?for=demo") == "greenhouse:demo"
    assert not sources.board_key("https://boards.greenhouse.io/embed/job_board?for=..")
    response = b'data: {"method":"notification"}\r\n\r\ndata: {"id":2, "result":{}}\r\n\r\n'
    assert sources._decode(response, "text/event-stream; charset=utf-8", {"id": 2})["result"] == {}
    with pytest.raises(ValueError):
        sources._decode(response, "text/event-stream", {"id": 3})


@pytest.mark.parametrize("code,size,accepted", [
    (200, 30, True), (302, 30, False), (429, 30, False), (200, 2 * 1024 * 1024 + 1, False)])
def test_board_network_boundary(monkeypatch, code, size, accepted):
    targets = []

    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"jobs":[]}'

    async def resolve(host, port):
        assert (host, port) == ("boards-api.greenhouse.io", 443)
        return ["192.0.2.1"]

    def transport(req):
        targets.append(str(req.url))
        assert req.method == "GET" and not req.content and "authorization" not in req.headers
        return httpx.Response(code, headers={"Content-Length": str(size), "Location": "https://example.invalid"},
                              stream=Body())

    def client(target, addresses, headers):
        assert target.host == "boards-api.greenhouse.io" and addresses == ["192.0.2.1"]
        return httpx.AsyncClient(transport=httpx.MockTransport(transport), headers=headers)

    monkeypatch.setattr(sources.ingestion, "_resolve_public_addresses", resolve)
    monkeypatch.setattr(sources.ingestion, "_create_fetch_client", client)
    result = asyncio.run(sources.snapshot(inbox.Search(), sources.Board(**BOARDS[0])))
    if accepted:
        assert result == []
    else:
        assert {302: "HTTP 302", 429: "Rate limited", 200: "size limit"}[code] in result
    assert targets == ["https://boards-api.greenhouse.io/v1/boards/demo/jobs"]


def ranking_examples(client):
    review.PROFILE.write_text("career_preferences:\n  target_roles: [Analyst]\n"
                              "  levels: [Associate]\n  preferred_industries: [Tech]\n")
    settings = {"boards": BOARDS[:1], "minimum": 50000, "use_profile": True, "locations": "US"}
    assert configure(client, settings, inbox.inbox()["revision"]).is_success
    # One unknown filter each (location vs pay). Hold source health and posting day equal.
    first, second = bridge.preview([
        dict(title="Analyst", company="One", applyUrl=HC_LINK, seniorityLevel="Senior"),
        dict(title="Analyst", company="Two", applyUrl="https://hiringcafe.com/job/second", location="US")])
    first.update(minimum=60000, job_url=gh(51)["absolute_url"])
    with get_db() as db:
        inbox._replace(db, BOARDS[0]["key"], [first], TODAY.isoformat())
        inbox._replace(db, sources.CONNECTED, [second], TODAY.isoformat())
        db.commit()
    return second


def test_preference_order_and_newest_across_pages(sources_api):
    client, _, requests = sources_api
    second = ranking_examples(client)
    rows = inbox.inbox()["items"]
    assert [(r["points"], r["preference_score"], r["preference_detail"]["net"]) for r in rows] == [
        ("7/9", 78, 5), ("4/4", 100, 4)]
    assert all(r["pick"] for r in rows)
    assert rows[1]["preference_detail"]["criteria"][-1] == ("Annual pay", None, 2)
    bridge.replace([dict(second, company=f"Sample {i}", job_url=f"https://hiringcafe.com/job/test-{i}",
                         published=(TODAY - timedelta(days=i)).date().isoformat()) for i in range(-1, 22)])
    picks = {r["key"] for r in inbox.inbox()["items"] if r["pick"]}
    pages = [client.post(BASE + f"inbox?newest=true&offset={offset}").json() for offset in (0, 20)]
    ordered = pages[0]["items"] + pages[1]["items"]
    assert all(p["newest"] for p in pages)
    assert [r["age_days"] for r in ordered[:22]] == list(range(22))
    assert {r["age_days"] for r in ordered[22:]} == {None, -1}
    assert {r["key"] for r in ordered if r["pick"]} == picks
    focused = client.post(BASE + "inbox?view=picks&newest=true").json()
    assert focused["total"] == 5 and {r["key"] for r in focused["items"]} == picks
    assert focused["summary"]["new_today"] == 24
    assert not requests


@pytest.mark.skipif(not (FRONTEND_DIST / "index.html").exists(), reason="Build frontend first")
@pytest.mark.parametrize("width", [375, 1280])
def test_inbox_browser_flow(sources_api, width):
    client, _, requests = sources_api

    def intercept(route):
        req = route.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ORIGIN + "/"):
            return route.abort()
        if path == "/api/settings/time":
            return route.fulfill(json={"timezone": "America/Chicago", "available_timezones": ["America/Chicago"]})
        if req.method == "GET" and (path in ("/", "/api/jobs/saved", "/api/pipeline/kanban")
                                    or path.startswith("/assets/")):
            result = client.get(path)
        elif req.method == "POST" and (path.startswith(BASE) or path == "/api/jobs/import"):
            assert req.headers.get("origin") == ORIGIN
            if path.startswith(BASE):
                assert req.headers.get("x-doorknock-action") == "discovery"
            result = client.post(req.url, json=req.post_data_json)
        else:
            return route.abort()
        route.fulfill(status=result.status_code, content_type=result.headers.get("content-type"),
                      body=result.content)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 850})
            page.route("**/*", intercept)
            page.set_default_timeout(5000)
            page.goto(ORIGIN + "/#saved")

            def button(label):
                return page.get_by_role("button", name=label, exact=True)

            page.get_by_text("Discovery Inbox", exact=True).click()
            button("Search preferences").click()
            page.get_by_label("Public search criteria").fill("Analyst openings")
            page.get_by_label("Board URL or key").fill("https://jobs.lever.co/demo")
            page.get_by_label("Employer", exact=True).fill("Beta")
            button("Add board").click()
            page.get_by_label("Check boards daily").check()
            page.get_by_label("Job titles").fill("Analyst")
            page.get_by_label("Locations", exact=True).fill("Example City")
            page.get_by_label("Remote work state").select_option("CO")
            page.get_by_label("Local cities or remote work").check()
            page.get_by_label("Rank by my local profile").check()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            button("Save preferences").click()
            button("Check boards now").click()
            button("Inbox (1)").wait_for()
            button("New today (1)").click()
            page.get_by_text("First seen in the current snapshots", exact=False).wait_for()
            # The remote listing needs a state check, even when newly observed.
            button("Picks (0)").click()
            page.get_by_text("No picks. Review the inbox", exact=False).wait_for()
            button("Inbox (1)").click()
            button("Dismiss").click()
            button("Dismissed (1)").click()
            button("Restore").click()
            button("Dismissed (0)").wait_for()
            button("Inbox (1)").click()
            button("Search HiringCafe").click()
            button("Inbox (2)").wait_for()
            button("Picks (1)").click()
            page.locator('button[aria-pressed=true]').filter(has_text="Picks (1)").wait_for()
            assert page.locator("article").filter(has_text="Beta").count() == 0
            button("Inbox (2)").click()
            page.get_by_text("Check whether remote work is available in CO").wait_for()
            page.get_by_text("Today’s pick", exact=True).wait_for()
            assert len(requests) == 3
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.locator("article").filter(has_text="HiringCafe").get_by_text("Review & save").click()
            page.get_by_text("This listing has no description attached.", exact=False).wait_for()
            page.keyboard.press("Escape")
            page.locator("article").filter(has_text="Beta").get_by_text("Review & save").click()
            with get_db() as db:
                assert not db.execute("SELECT 1 FROM jobs").fetchone()
            button("Save locally without AI").click()
            button("Inbox (1)").wait_for()
            with get_db() as db:
                saved = db.execute("SELECT * FROM jobs").fetchall()
                assert len(saved) == 1 and saved[0]["source"] == "lever:demo"
                assert saved[0]["salary_max"] == 80000 and "Reporting" in saved[0]["job_description"]
                assert db.execute("SELECT current_stage FROM applications").fetchone()[0] == "saved"
            second = ranking_examples(client)
            button("Refresh inbox").click()
            page.get_by_text("Preferences 78%", exact=False).wait_for()
            cards = page.locator("article").filter(has_text="Why this score?")
            assert cards.count() == 2 and "7/9" in cards.first.inner_text() and "4/4" in cards.last.inner_text()
            cards.first.locator("summary").filter(has_text="Net +5").click()
            cards.last.locator("summary").filter(has_text="Net +4").click()
            assert "7 earned − 2 missed = +5" in cards.first.inner_text()
            assert "Annual pay · Unknown" in cards.last.inner_text()
            page.get_by_text("How today's picks", exact=False).click()
            page.get_by_text("7/9 (78%) earns +5", exact=False).wait_for()
            bridge.replace([dict(second, published=TODAY.date().isoformat())])
            page.get_by_label("Sort by").select_option("newest")
            cards.first.get_by_text("Preferences 100%", exact=False).wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            assert len(requests) == 3
        finally:
            browser.close()


@pytest.mark.parametrize("location,requirements,status", [
    ("US", "Ohio residents only.", "restricted"),
    ("United States", "Candidates must be located in Ohio.", "restricted"),
    ("US", "Remote - Ohio only.", "restricted"),
    ("US", "Candidates must   be located in Canada.", "review"),
    ("US", "Must be located in OH, OR, CO.", "listed"),
    ("US", "UT, CO and NV residents only.", "listed"),
    ("US", "Ohio or Michigan residents only.", "restricted"),
    ("US", "Colorado residents are not eligible.", "restricted"),
    ("US", "Candidates must not reside in Colorado.", "restricted"),
    ("US", "You may not be located in CO.", "restricted"),
    ("US", "This position is not open to Colorado residents.", "restricted"),
    ("Canada", "Colorado residents only.", "review"),
    ("Colorado", "Ohio residents only.", "review"),
    ("US", "Ohio residents are ineligible.", "us"),
    ("US", "Must be located in one of the following states: UT, CO.", "listed"),
    ("US", "Must be located in the US and able to work.", "us"),
    ("US", "Must be located in Denver, Colorado.", "review"),
    ("US", "Must be located in CO. Ohio residents only.", "review"),
    ("US", "Not Ohio residents only.", "review"),
    ("US", "Our team serves Ohio residents.", "us"),
    ("US", "Remote within the following states: TX, NC, AZ This position delivers value.", "restricted"),
    ("United States", "Remote role within the State of Michigan or Illinois.", "restricted"),
    ("United States", "You live in one of these states: Florida, Georgia, or Texas Key Skills", "restricted"),
    ("United States", "Must reside in Colorado or Utah.", "listed"),
    ("Remote US (excluding CO)", "", "restricted"),
    ("United States", "Not available in Colorado.", "restricted"),
    ("Remote - UK", "", "review"),
    ("Remote - USA", "", "us"),
    ("Colorado", "", "listed"),
    ("Arizona", "", "review"),
    ("Remote", "", "review"),
    ("Colorado", "Remote in Colorado. Excluding CO.", "review"),
])
def test_state_signals(location, requirements, status):
    job = dict(location=location, workplace="remote", requirements=requirements)
    assert review.remote_status(job, "CO") == status
    assert not review.remote_status(job, "")
    assert not review.remote_status({**job, "workplace": "hybrid"}, "CO")


def test_remote_picks_keep_links_and_reject_conflicting_evidence(sources_api):
    client, _, _ = sources_api
    configure(client, {"remote_state": "OR"})
    rows = [
        dict(title=title, company="Example", location="US", workplaceType="Remote",
             requirementsSummary=req, applyUrl=f"https://hiringcafe.com/job/sample-{i}")
        for i, (title, req) in enumerate([
            ("Analyst (Ohio residents only)", ""), ("Coordinator", "Must be located in Ohio."),
            ("Researcher", "OH OR CO residents only."), ("Writer", "OR, NV residents only."),
            ("Assistant", "Eligible states: Oregon. Excluding OR."),
            ("Reviewer", "Must reside in OH, OR, CO.")])]
    bridge.replace(bridge.preview(rows))
    result = {r["job_url"]: (r["remote_status"], r["pick"]) for r in inbox.inbox()["items"]}
    assert [result[r["applyUrl"]] for r in rows] == [
        ("restricted", False), ("restricted", False), ("restricted", False), ("listed", True),
        ("review", False), ("listed", True)]


def test_missing_work_mode_with_remote_state_needs_review(sources_api):
    client, feeds, _ = sources_api
    configure(client, {"boards": BOARDS[:1], "remote_state": "CO"})
    feeds["boards-api.greenhouse.io"]["jobs"] = [
        dict(gh(1, "Remote analyst - Ohio residents only"), location={"name": "US"}),
        dict(gh(2, "Remote analyst"), location={"name": "US"})]
    rows = run(client)["items"]
    assert all(r["check_mode"] and not r["pick"] for r in rows)
    assert rows[-1]["remote_status"] == "restricted"


def test_date_display_and_sort_use_same_local_day(sources_api, monkeypatch):
    monkeypatch.setattr(clock, "local_now", lambda: TODAY.astimezone(timezone(timedelta(hours=-6))))
    bridge.replace(bridge.preview([
        dict(title="Analyst", company="Example", datePosted=stamp, applyUrl=f"https://hiringcafe.com/job/date-{i}")
        for i, stamp in enumerate(["2026-01-09T01:00:00Z", "2026-01-09", "unavailable"])]))
    assert [(r["posted_day"], r["age_days"]) for r in inbox.inbox(newest=True)["items"]] == [
        ("2026-01-09", 0), ("2026-01-08", 1), (None, None)]


def test_local_or_remote_without_hiding_restricted_leads(sources_api):
    client, feeds, _ = sources_api
    assert configure(client, {"local_or_remote": True}).status_code == 422
    assert configure(client, {"remote_state": "XX"}).status_code == 422
    board = feeds["boards-api.greenhouse.io"]
    board["jobs"] = [gh(1), dict(gh(2), location={"name": "Remote - USA"})]
    feeds["api.lever.co"][0]["descriptionPlain"] = "Must reside in NV or AZ."
    configure(client, {**PREFS, "locations": "Example City", "modes": "onsite", "remote_state": "co",
                       "local_or_remote": True})
    result = run(client)
    assert result["counts"]["active"] == 3
    assert result["search"]["remote_state"] == "CO"
    assert sum(row["pick"] for row in result["items"]) == 1
    assert result["items"][0]["remote_status"] == "us"
    assert result["items"][-1]["remote_status"] == "restricted"
    assert not result["items"][-1]["pick"]


def test_duplicates_across_pages_and_five_distinct_picks(sources_api):
    client, feeds, _ = sources_api
    configure(client, {"boards": BOARDS[:1]})
    feeds["boards-api.greenhouse.io"]["jobs"] = [gh(i, "Role " + str(i)) for i in range(25)] + [gh(99, "Role 0")]
    data = run(client)
    second = inbox.inbox(offset=20)
    both = data["items"] + second["items"]
    assert sum(bool(x["pick"]) for x in both) == 5
    assert len({x["title"] for x in both if x["pick"]}) == 5
    copies = [x for x in both if x["similar"]]
    assert len(copies) == 2 and copies[0]["alternatives"][0]["job_url"] == copies[1]["job_url"]
    assert not copies[1]["pick"] and not copies[0]["matches"]
    inbox.decision(copies[0]["key"], True)
    assert all(not x["similar"] for x in inbox.inbox()["items"])


def test_profile_scope_salary_and_staleness(sources_api, monkeypatch):
    client, feeds, requests = sources_api
    review.PROFILE.write_text("full_name: never-share\ncareer_preferences:\n  target_roles: [Data Analyst]\n"
                              "  levels: [Mid-level]\n  preferred_industries: [Tech]\n", encoding="utf-8")
    feeds["api.lever.co"][0]["salaryRange"].pop("max")
    configure(client, {**PREFS, "use_profile": True, "minimum": 55000})
    data = run(client)
    assert data["profile_available"]
    assert data["items"][0]["points"] == "3/7"
    assert data["items"][0]["company"] == "Beta"
    assert next(j["points"] for j in data["items"] if j["title"] == "Data Analyst") == "5/5"
    assert "never-share" not in json.dumps(data)
    data = run(client, "hiringcafe")
    assert requests[-2][1]["params"]["arguments"]["prompt"] == PREFS["prompt"]
    assert "never-share" not in json.dumps(requests)
    assert "Data Analyst" not in json.dumps(requests)
    monkeypatch.setattr(clock, "local_now", lambda: TODAY + timedelta(days=8))
    assert all(row["old_snapshot"] and not row["pick"] for row in inbox.inbox()["items"])


def test_older_and_unknown_postings_stay_distinct(sources_api):
    client, feeds, _ = sources_api
    configure(client, {"boards": BOARDS[:1]})
    feeds["boards-api.greenhouse.io"]["jobs"] = [
        {**gh(1), "first_published": "2025-11-30T10:00:00Z"}, gh(2),
        {**gh(3, "Recent"), "first_published": "2026-01-08T10:00:00Z"},
        {**gh(4, "Future"), "first_published": "2026-02-08T10:00:00Z"}]
    data = run(client)
    assert data["items"][0]["age_days"] == 1
    assert {r["age_days"] for r in data["items"] if r["pick"]} == {None, 1}


def test_handoff_is_separate_and_prefers_latest_snapshot(sources_api, monkeypatch):
    client, _, requests = sources_api
    raw = {"title": "Original", "company": "Example", "applyUrl": HC_LINK, "private": "never use"}
    leads = bridge.preview({"jobs": [raw, raw]})
    assert not requests and not inbox.inbox()["items"] and len(leads) == 1
    bridge.replace(leads)
    assert not requests and inbox.inbox()["items"][0]["title"] == "Original"
    configure(client, {"prompt": "Analyst openings"})
    monkeypatch.setattr(clock, "utc_now", lambda: TODAY + timedelta(days=12))
    monkeypatch.setattr(clock, "local_now", lambda: TODAY + timedelta(days=12))
    data = run(client, "hiringcafe")
    assert len(data["items"]) == 1 and data["items"][0]["title"] == "Analyst"
    assert data["items"][0]["first_seen"] == TODAY.isoformat()
    assert not data["items"][0]["old_snapshot"]
    bridge.replace([])
    assert len(inbox.inbox()["items"]) == 1
    with get_db() as db:
        assert not db.execute("SELECT 1 FROM jobs").fetchone()
        assert not db.execute("SELECT 1 FROM applications").fetchone()


@pytest.mark.parametrize("link", ["https://example.invalid/job/x", "https://hiringcafe.com/settings",
                                  "https://hiringcafe.com/job/", "http://hiringcafe.com/job/demo"])
def test_bridge_rejects_non_listing_links(link):
    with pytest.raises(ValueError):
        bridge.preview([{"title": "Demo", "company": "Example", "applyUrl": link}])


def test_feedback_changed_at_same_count(sources_api):
    client, _, _ = sources_api
    configure(client)
    run(client)
    inbox.decision(gh(1)["absolute_url"], True)
    before = inbox.inbox()["feedback_version"]
    inbox.decision(gh(1)["absolute_url"], False)
    inbox.decision(gh(2)["absolute_url"], True)
    assert client.post(BASE+"clear-dismissals",
                       json={"revision": 1, "count": 1, "feedback_version": before}).status_code == 409
    assert inbox.inbox()["feedback"] == 1
