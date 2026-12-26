import json
import pytest
import yaml
from pypdf import PdfWriter
from app import apply


def test_memory(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("application_answers: {}\n")
    apply.remember(p, "Mode?", "Remote", "site")
    profile = yaml.safe_load(p.read_bytes())
    assert apply.direct(profile, "Mode? *", "site")["value"] == "Remote"
    assert apply.direct(profile, "Mode?", "other")["level"] == "L4"
    entry = next(iter(profile["application_answers"].values()))
    for change in (dict(valid_until="2001-01-01"), dict(type="generated"), dict(status="pending")):
        assert not apply.current({**entry, **change}, "site")
    assert list(tmp_path.rglob("*.bak"))
    apply.remember(p, "Mode", "Hybrid", "site")
    updated = yaml.safe_load(p.read_bytes())
    assert list(updated["application_answers"]) == list(profile["application_answers"])
    assert apply.direct(updated, "Mode?", "site")["value"] == "Hybrid"
    assert apply.direct(updated, "Mode for another country?", "site")["level"] == "L4"
    with pytest.raises(ValueError):
        apply.remember(p, "Signature", "X", "global")


def test_draft():
    class Fake:
        async def generate_json(self, prompt, system_instruction):
            assert list(json.loads(prompt)["questions"]) == ["0", "1"]
            return {"answers": {str(i): dict(level=level, value="Example", basis="project")
                                for i, level in enumerate(["L3", "L2", "L2"])}}
    rows = [dict(label=q, basis="unknown", kind="text") for q in
            ("Why this role?", "Strongest skill?", "Visa sponsorship?")]
    apply.draft(rows, "Synthetic", Fake())
    assert [r.get("level") for r in rows] == ["L3", "L2", None]


def test_unindexed_pdf_is_not_an_attachment(tmp_path):
    path = tmp_path / "demo/resume/v001/preview.pdf"
    path.parent.mkdir(parents=True)
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(path)
    (path.parent / "preview.json").write_text("{}")
    with pytest.raises(ValueError):
        apply.pdf(path, tmp_path, "resume", "demo")


@pytest.fixture
def published(tmp_path):
    import typst
    path = tmp_path / "demo/resume/v001/test.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(typst.compile(b"Sample document"))
    (path.parents[2] / "workspace-metadata.json").write_text(json.dumps({
        "job_id": "demo", "documents": {"resume": {"committed_versions": {"v001": path.name}}}}))
    (path.parent / "workspace-metadata.json").write_text(json.dumps({
        "job_id": "demo", "document_type": "resume", "version": "v001",
        "success": True, "publication_protocol": "indexed-v1"}))
    return path


def test_attachment_requires_job_index_and_unchanged_content(published, tmp_path):
    import typst
    with pytest.raises(ValueError):
        apply.pdf(published, tmp_path, "resume", "other")
    with pytest.raises(ValueError):
        apply.pdf(published, tmp_path, "cover-letter", "demo")
    copy = published.with_name("draft.pdf")
    copy.write_bytes(published.read_bytes())
    with pytest.raises(ValueError):
        apply.pdf(copy, tmp_path, "resume", "demo")
    preview = apply.pdf(published, tmp_path, "resume", "demo")
    published.write_bytes(typst.compile(b"Changed"))
    with pytest.raises(ValueError, match="changed"):
        preview.read_verified(tmp_path)


def test_submission_snapshot_is_job_bound_and_reversible(client, tmp_path, published, monkeypatch):
    from app.database import get_db, init_db
    from app.services import submission
    import typst

    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(submission, "APPLICATIONS_DIR", tmp_path)
    init_db()
    with get_db() as conn:
        conn.execute("INSERT INTO jobs(id, title, company, job_description, suitability_score) "
                     "VALUES ('demo','Role','Example','Original description',85)")
        conn.execute("INSERT INTO applications(id,job_id) VALUES ('app','demo')")
        conn.commit()
    choices = client.get("/api/jobs/demo/submission-options").json()
    doc, = choices["resume"]
    assert doc["filename"] == published.name
    assert not choices["cover_letter"]
    assert not client.get("/api/jobs/unrelated/submission-options").json()["resume"]
    endpoint = "/api/pipeline/applications/app/"
    data = {"event_type": "application_submitted", "occurred_at": "2024-01-02T12:00:00Z",
            "submitted_resume": "v001:" + doc["sha256"], "submitted_cover_letter": "external"}
    original = published.read_bytes()
    published.write_bytes(typst.compile(b"Different document"))
    assert client.post(endpoint + "cadence", json=data).status_code == 400
    published.write_bytes(original)
    assert client.post(endpoint + "cadence", json={**data, "event_type": "message_received"}).status_code == 400
    assert not client.get("/api/jobs/demo").json()["timeline"]
    result = client.post(endpoint + "cadence", json=data)
    assert result.status_code == 200, result.text
    event_id = result.json()["recorded_event_id"]
    with get_db() as conn:
        conn.execute("UPDATE jobs SET job_description='Later', suitability_score=40")
        conn.commit()
    assert client.post(endpoint + "cadence", json=data).status_code == 200
    event, = client.get("/api/jobs/demo").json()["timeline"]
    snap = event["submission"]
    assert snap["documents"] == {"resume": doc, "cover_letter": {"version": "external"}}
    assert snap["posting_at_recording"]["job_description"] == "Original description"
    assert snap["posting_at_recording"]["suitability_score"] == 85
    assert client.delete(endpoint + "timeline/" + event_id).is_success
    assert not client.get("/api/jobs/demo").json()["timeline"]
    assert client.post(endpoint + "timeline/" + event_id + "/restore").is_success
    assert client.get("/api/jobs/demo").json()["timeline"][0]["submission"] == snap


def test_local_form(tmp_path, published):
    path = published
    with apply.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome", headless=True)
        except Exception as exc:
            if "not found" in str(exc).lower():
                pytest.skip("Chrome unavailable")
            raise
        page = browser.new_page()
        page.set_content("""<form onsubmit="window.sent=true;return false">
            <label>Email *<input type=email required></label>
            <textarea aria-label="Why?"></textarea>
            <select aria-label="Mode"><option value="">Choose</option><option>Remote</option></select>
            <input type=file aria-label="Resume" hidden>
            <input aria-label="Signature"><input type=password><button>Submit</button></form>""")
        rows, controls = apply.scan(page, {"email": "sample@example.invalid"})
        assert len(rows) == 4
        rows[1]["value"] = "Sample"
        rows[2]["value"] = "Remote"
        files = {3: apply.pdf(path, tmp_path, "resume", "demo")}
        page.locator("textarea").evaluate("e=>e.setAttribute('aria-label','Changed')")
        with pytest.raises(ValueError):
            apply.fill(page, page.url, rows, controls, files, root=tmp_path)
        assert not controls[0].input_value()
        page.locator("textarea").evaluate("e=>e.setAttribute('aria-label','Why?')")
        assert apply.fill(page, page.url, rows, controls, files, root=tmp_path) == 4
        assert page.evaluate("document.querySelector('[type=file]').files[0].size") == path.stat().st_size
        assert not page.evaluate("window.sent")
        browser.close()
