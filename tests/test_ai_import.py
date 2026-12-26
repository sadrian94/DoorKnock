from unittest.mock import AsyncMock, Mock

import pytest
import yaml


@pytest.fixture
def synthetic_evidence_file(tmp_path, monkeypatch):
    path = tmp_path / "workspace" / "master_evidence" / "master_evidence.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        yaml.safe_dump({
            "schema_version": 1,
            "headline": "Sample Analyst",
            "experiences": [{
                "id": "synthetic-experience-1",
                "company": "Apex Logistics",
                "role": "Operations Analyst",
                "location": "Sample City",
                "dates": "2024-2025",
                "bullets": [{
                    "id": "synthetic-bullet-1",
                    "category": "reporting",
                    "tags": ["sample"],
                    "metrics": ["12% synthetic change"],
                    "text": "Built a synthetic reporting workflow.",
                }],
            }],
            "projects": [],
            "technical_skills": {"analytics_and_bi": ["SQL"]},
            "education": [],
            "certifications": {"primary": [], "secondary": []},
        }, sort_keys=False),
        encoding="utf-8",
    )
    monkeypatch.setattr("app.evidence.DOORKNOCK_MASTER_EVIDENCE_YAML_PATH", path)
    return path

def test_analyze_provider_unavailable(client, monkeypatch):
    monkeypatch.setattr("app.api.import_job.require_ai_client",
                        Mock(side_effect=ValueError("Synthetic provider unavailable")))
    res = client.post("/api/jobs/analyze", json={"text": "Synthetic posting for an operations analyst role."})
    assert res.status_code == 400
    assert res.json()["detail"] == "Synthetic provider unavailable"


def test_analyze_rejects_empty_input(client, monkeypatch):
    monkeypatch.setattr("app.api.import_job.require_ai_client", object)
    analyze = AsyncMock(return_value={})
    monkeypatch.setattr("app.api.import_job.analyze_job_posting", analyze)
    res = client.post("/api/jobs/analyze", json={})
    assert res.status_code == 400
    assert res.json()["detail"].startswith("Please provide job description text")
    analyze.assert_not_called()

def test_import_job_endpoint(client):
    payload = {
        "title": "Senior Systems & Data Analyst",
        "company": "Enterprise Horizon Inc",
        "location": "Sample City",
        "workplace_type": "hybrid",
        "salary_min": 95000,
        "salary_max": 120000,
        "job_url": "https://example.com/jobs/123",
        "job_description": "Looking for a Business Systems Analyst with Python and SQL experience.",
        "job_brief": "Core analyst role governing operational data flows and reporting.",
        "suitability_score": 92.0,
        "suitability_reason": "The sample analysis identified relevant operational reporting experience.",
        "source": "direct_import"
    }

    job_id = None
    try:
        res = client.post("/api/jobs/import", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["ok"] is True
        assert "job" in data
        assert data["job"]["title"] == "Senior Systems & Data Analyst"
        assert data["job"]["company"] == "Enterprise Horizon Inc"
        assert "application_id" in data
        job_id = data["job"]["id"]

        # Verify job appears in saved jobs
        saved_res = client.get("/api/jobs/saved?search=Enterprise+Horizon")
        assert saved_res.status_code == 200
        saved_jobs = saved_res.json()["jobs"]
        assert any(j["company"] == "Enterprise Horizon Inc" for j in saved_jobs)
    finally:
        if job_id:
            client.delete(f"/api/jobs/{job_id}")

@pytest.fixture
def manual_import(tmp_path, monkeypatch):
    from app.database import get_db, init_db
    from app.api import import_job
    from fastapi import BackgroundTasks

    db_path = tmp_path / "manual-import.db"
    init_db(db_path)
    monkeypatch.setattr(import_job, "get_db", lambda: get_db(db_path))

    def submit(url, **changes):
        payload = dict(title="Sample Analyst", company="Sample Employer",
                       job_description="Synthetic posting", job_url=url)
        tasks = BackgroundTasks()
        request = import_job.ImportConfirmedJobRequest.model_validate(payload | changes)
        result = import_job.import_job(request, tasks)
        return result, [task.args for task in tasks.tasks]

    return submit, lambda: get_db(db_path)


@pytest.mark.anyio
async def test_long_posting_preserves_tail_and_stores_whole_text(monkeypatch):
    from app.ai import analyzer
    monkeypatch.setattr(analyzer, "get_candidate_profile_context", lambda: "Synthetic evidence")
    posting = "Opening duties" + "x" * 14000 + "Final eligibility condition"

    class Provider:
        async def generate_json(self, prompt, system_instruction):
            assert "Opening duties" in prompt and "Final eligibility condition" in prompt
            assert "Middle of posting omitted" in prompt
            return {}

    result = await analyzer.analyze_job_posting(posting, gemini_client=Provider())
    assert result["raw_text"] == posting and result["excerpt_used"]


def test_local_only_and_tracking_url_variants(manual_import):
    submit, connect = manual_import
    base = "https://jobs.example.test/post?req=A"
    first, tasks = submit(base + "&utm_source=mail#one")
    assert not tasks and first["job"]["company_recon_status"] is None
    assert first["job"]["workplace_type"] is None
    retry, tasks = submit(base + "#one", run_recon=True)
    assert not tasks and retry == first
    with connect() as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1


def test_retry_preserves_original_application_and_research(manual_import):
    submit, connect = manual_import
    url = "https://jobs.example.test/openings?req=A#detail"
    first, tasks = submit(url, run_recon=True)
    job_id, app_id = first["job"]["id"], first["application_id"]
    assert tasks == [(job_id,)]
    with connect() as conn:
        conn.execute("UPDATE jobs SET company_recon_status='completed' WHERE id=?", (job_id,))
        conn.execute("UPDATE applications SET current_stage='applied' WHERE id=?", (app_id,))
        conn.execute("INSERT INTO timeline_events (id, application_id, event_type, title) "
                     "VALUES ('event', ?, 'stage_change', 'Applied')", (app_id,))
        conn.commit()
        original_job = dict(conn.execute("SELECT * FROM jobs").fetchone())
    retry, tasks = submit(url, title="Different title", source="another_source")
    assert retry == {"ok": True, "job": original_job, "application_id": app_id}
    assert not tasks
    with connect() as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1
        assert [tuple(r) for r in conn.execute("SELECT id,current_stage FROM applications")] == [(app_id, "applied")]
        assert [tuple(r) for r in conn.execute("SELECT id,application_id FROM timeline_events")] == [("event", app_id)]


def test_distinct_urls_and_url_less_imports_stay_separate(manual_import):
    submit, _ = manual_import
    base = "https://jobs.example.test/openings"
    urls = [base + "?req=A#one", base + "?req=B#one", base + "?req=A#two", None, None, "  "]
    results = [submit(url, run_recon=True) for url in urls]
    assert len({r["job"]["id"] for r, _ in results}) == len(urls)
    assert len({r["application_id"] for r, _ in results}) == len(urls)
    assert all(tasks == [(r["job"]["id"],)] for r, tasks in results)


def test_simultaneous_imports_queue_one_recon(manual_import):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    submit, connect = manual_import
    start = Barrier(4)

    def retry(_):
        start.wait(timeout=10)
        return submit("https://jobs.example.test/openings/shared", run_recon=True)

    with ThreadPoolExecutor(max_workers=start.parties) as pool:
        results = list(pool.map(retry, range(start.parties)))
    first = results[0][0]
    assert all(result == first for result, _ in results)
    assert [task for _, tasks in results for task in tasks] == [(first["job"]["id"],)]
    with connect() as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM applications").fetchone()[0] == 1


@pytest.mark.anyio
async def test_v2_tactical_brief_schema_mappings(synthetic_evidence_file):
    from app.ai.analyzer import analyze_job_posting

    mock_client = AsyncMock()
    mock_client.generate_json.return_value = {
        "title": "Lead Operations Analyst",
        "company": "Apex Freight Logistics",
        "triage": {
            "decision": "STRONG_KNOCK",
            "dealbreakers_detected": ["None"],
            "strategic_thesis": "Strong alignment with logistics reconciliation pipelines."
        },
        "employer_mandate": {
            "role_archetype": "OPTIMIZER",
            "acute_operational_frictions": [
                "Manual route schedule reconciliation latency",
                "Vendor SLA audit discrepancy tracking"
            ],
            "immediate_value_hook": "Deploys automated Python models to slash reconciliation cycle times."
        },
        "gaps_and_mitigation": [
            {
                "gap": "Lack of specialized TMS vendor platform exposure",
                "severity": "LOW",
                "compensating_evidence": "Extensive relational SQL data validation experience"
            }
        ]
    }

    result = await analyze_job_posting("Sample raw job text", gemini_client=mock_client)
    assert "Apex Logistics" in mock_client.generate_json.call_args.kwargs["prompt"]
    assert result["triage"]["decision"] == "STRONG_KNOCK"
    assert result["employer_mandate"]["role_archetype"] == "OPTIMIZER"
    # Verify backward compatibility mappings
    assert result["employer_pain_points"] == result["employer_mandate"]["acute_operational_frictions"]
    assert result["gaps_or_risks"] == ["Lack of specialized TMS vendor platform exposure"]
    assert result["suitability_reason"] == "Strong alignment with logistics reconciliation pipelines."
