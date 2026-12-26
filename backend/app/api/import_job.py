import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, StrictBool

from ..ai.analyzer import analyze_job_posting
from ..ai.codex import CodexError
from ..ai.gemini import GeminiError
from ..ai.provider import require_ai_client
from ..clock import utc_now
from ..database import get_db
from ..services.ingestion import FetchedJobText, fetch_url_page, fetch_url_text
from .jobs import run_queued_company_recon

router = APIRouter(prefix="/api/jobs", tags=["import"])


class AnalyzeRequest(BaseModel):
    url: Optional[str] = None
    text: Optional[str] = None


class ImportConfirmedJobRequest(BaseModel):
    title: str
    company: str
    company_url: Optional[str] = None
    location: Optional[str] = None
    workplace_type: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = "USD"
    salary_interval: Optional[str] = "year"
    job_url: Optional[str] = None
    job_description: str
    job_brief: Optional[str] = None
    suitability_score: Optional[float] = None
    suitability_reason: Optional[str] = None
    analysis_json: Optional[str] = None
    source: str = "direct_import"
    run_recon: StrictBool = False


def posting_key(url: str | None) -> str:
    """Ignore only marketing parameters. ATS identifiers and fragments are opaque."""
    base, _, fragment = (url or "").strip().partition("#")
    path, _, query = base.partition("?")
    tracking = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id"}
    kept = [part for part in query.split("&") if part.partition("=")[0].lower() not in tracking]
    return path + ("?" + "&".join(kept) if any(kept) else "") + ("#" + fragment if fragment else "")


class FetchUrlRequest(BaseModel):
    url: str


@router.post("/fetch-url")
async def fetch_url_endpoint(req: FetchUrlRequest):
    """Fetch webpage content and extract clean text for JD textarea."""
    url = req.url.strip() if req.url else ""
    result = await fetch_url_page(url)
    return {"url": url, "text": result.text, "extraction_method": result.extraction_method}


@router.post("/analyze")
async def analyze_job(req: AnalyzeRequest):
    """Fetch/receive JD and run match analysis with the selected provider."""
    try:
        ai_client = require_ai_client()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # CRITICAL: Always prioritize the text explicitly in the textarea!
    # Only fall back to fetching the URL if the text box was left empty.
    raw_text = req.text
    if (not raw_text or len(raw_text.strip()) < 30) and req.url:
        raw_text = await fetch_url_text(req.url)
    elif not raw_text or len(raw_text.strip()) < 30:
        raise HTTPException(
            status_code=400,
            detail="Please provide job description text (paste into the box or click 'Fetch JD' above).",
        )

    try:
        analysis = await analyze_job_posting(raw_text=raw_text, source_url=req.url, gemini_client=ai_client)
        return analysis
    except (GeminiError, CodexError) as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.post("/import")
def import_job(req: ImportConfirmedJobRequest, background_tasks: BackgroundTasks):
    """Save the analyzed job into DoorKnock database and create an application in 'saved' stage."""
    job_id = str(uuid.uuid4())
    app_id = str(uuid.uuid4())
    now_str = utc_now().isoformat()

    posting_url = (req.job_url or "").strip() or None
    with get_db() as conn:
        if posting_url:
            # Reserve the writer before checking, so concurrent retries see the winner.
            conn.create_function("posting_key", 1, posting_key, deterministic=True)
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("""
                SELECT j.*, a.id AS application_id FROM jobs j
                JOIN applications a ON a.job_id = j.id
                WHERE j.job_url IS NOT NULL AND posting_key(j.job_url) = ?
                ORDER BY j.rowid LIMIT 1
            """, (posting_key(posting_url),)).fetchone()
            if existing is not None:
                job = dict(existing)
                app_id = job.pop("application_id")
                return {"ok": True, "job": job, "application_id": app_id}

        conn.execute("""
            INSERT INTO jobs (
                id, source, source_job_id, title, company, company_url,
                location, workplace_type, salary_min, salary_max, salary_currency, salary_interval,
                job_url, application_url, job_description, job_brief,
                suitability_score, suitability_reason, analysis_json, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'saved', ?, ?)
        """, (
            job_id,
            req.source,
            None,
            req.title,
            req.company,
            req.company_url,
            req.location,
            req.workplace_type,
            req.salary_min,
            req.salary_max,
            req.salary_currency or "USD",
            req.salary_interval or "year",
            posting_url,
            posting_url,
            req.job_description,
            req.job_brief,
            req.suitability_score,
            req.suitability_reason,
            req.analysis_json,
            now_str,
            now_str,
        ))

        conn.execute("""
            INSERT INTO applications (
                id, job_id, current_stage, created_at, updated_at
            ) VALUES (?, ?, 'saved', ?, ?)
        """, (app_id, job_id, now_str, now_str))

        if req.run_recon:
            conn.execute("UPDATE jobs SET company_recon_status = 'pending' WHERE id = ?", (job_id,))

        conn.commit()

        job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if req.run_recon:
            background_tasks.add_task(run_queued_company_recon, job_id)
        return {"ok": True, "job": dict(job), "application_id": app_id}
