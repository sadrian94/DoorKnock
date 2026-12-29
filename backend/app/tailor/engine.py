import json
import hashlib
import logging
import re
import shutil
import uuid
import os
from contextlib import contextmanager
from ..clock import local_today, utc_now
from pathlib import Path
from typing import Dict, Any, Optional
import yaml
from pypdf import PdfReader

from ..config import (
    WORKSPACE_DIR,
    APPLICATIONS_DIR,
)
from ..ai.provider import AIClient, get_ai_client
from .compiler import compile_document
from .settings import get_resume_settings
from .validation import validate_resume_evidence, validate_letter_evidence
from .alignment import (
    ALIGNMENT_INSTRUCTION, REVIEW_INSTRUCTION, evidence_index,
    validate_alignment, validate_claim_review, keyword_report,
    build_rewrite_context,
)
from .naming import (
    generate_application_workspace_dirname,
    generate_document_filename,
    get_candidate_display_name,
)

logger = logging.getLogger("doorknock.tailor.engine")


@contextmanager
def _publication_lock(app_dir: Path):
    """Fail closed on concurrent publication across processes."""
    lock = app_dir / ".tailor-publication.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError("Another publication is active or its lock needs inspection") from exc
    try:
        yield
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)


def _resume_skills_without_coursework_labels(skills):
    """Keep supported skill names while leaving provenance in the evidence record."""
    cleaned = []
    for skill in skills:
        entry = dict(skill)
        field = "items" if "items" in entry else "skills"
        value = entry.get(field)
        if isinstance(value, str):
            entry[field] = re.sub(r"\s*\(coursework\)", "", value, flags=re.IGNORECASE)
        cleaned.append(entry)
    return cleaned


def _normalize_letter_addressing(letter_payload: Optional[Dict[str, Any]], company: str) -> tuple[str, str]:
    """Keep cover-letter recipient and salutation aligned when either field is blank or defaulted."""
    payload = letter_payload or {}
    raw_recipient = re.sub(r"^To:\s*", "", str(payload.get("recipient_title") or "").strip(), flags=re.IGNORECASE).strip()
    recipient_title = raw_recipient or "Hiring Team"
    raw_salutation = str(payload.get("salutation") or "").strip()
    raw_salutation = re.sub(r"^Dear\s+", "", raw_salutation, flags=re.IGNORECASE).rstrip(",").strip()
    if raw_salutation:
        salutation = raw_salutation
    elif raw_recipient and raw_recipient.casefold() != "hiring team":
        salutation = raw_recipient
    else:
        salutation = f"{company} Hiring Team"
    return recipient_title, salutation

def _application_key(job_data: Dict[str, Any]) -> str:
    if job_data.get("id"):
        return str(job_data["id"])
    source = "\0".join(str(job_data.get(key, "")) for key in ("company", "title", "raw_text"))
    return "jd:" + hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]

def _application_dir(job_data: Dict[str, Any], company: str, title: str, date_stamp: str) -> Path:
    key = _application_key(job_data)
    if APPLICATIONS_DIR.is_dir():
        matching = []
        for directory in APPLICATIONS_DIR.iterdir():
            if not directory.is_dir():
                continue
            sources = [directory / "workspace-metadata.json"]
            sources.extend(directory.glob(".tailor-preview-*/preview.json"))
            for metadata_path in sources:
                try:
                    raw = metadata_path.read_bytes()
                    if metadata_path.name == "preview.json":
                        receipt = metadata_path.parent.with_suffix(".sha256")
                        if _preview_digest(raw, directory) != receipt.read_text(encoding="utf-8"):
                            continue
                    metadata = json.loads(raw)
                except (OSError, ValueError):
                    continue
                if isinstance(metadata, dict) and (metadata.get("application_key") == key or (
                        job_data.get("id") and metadata.get("job_id") == job_data["id"])):
                    matching.append(directory)
                    break
        if len(matching) > 1:
            raise ValueError("Multiple application directories share this key; reconcile them before tailoring")
        if matching:
            return matching[0]
    raw_applied = str(job_data.get("applied_date") or "").strip()[:10]
    date_part = raw_applied if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_applied) else (date_stamp or local_today().isoformat())
    short_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:6]
    return APPLICATIONS_DIR / generate_application_workspace_dirname(
        company,
        title,
        date_str=date_part,
        short_id=short_id,
    )

def _next_version_number(app_dir: Path, doc_type: str) -> int:
    from ..services.documents import scan_document_versions
    highest = 0
    for entry in scan_document_versions(app_dir, doc_type)["versions"]:
        match = re.fullmatch(r"v(\d+)", entry["version"])
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1

def _preview_digest(metadata: bytes, app_dir: Path) -> str:
    return hashlib.sha256(str(app_dir.resolve()).encode("utf-8") + b"\0" + metadata).hexdigest()


def publish_reviewed_preview(preview_dir: Path, expected_pdf_sha256: str) -> Dict[str, Any]:
    """Publish the exact previously previewed bytes, without recompiling."""
    preview_dir = Path(preview_dir)
    if preview_dir.is_symlink() or not re.fullmatch(r"\.tailor-preview-[0-9a-f]{32}", preview_dir.name):
        raise ValueError("Invalid preview directory")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_pdf_sha256):
        raise ValueError("Expected reviewed PDF SHA256 is required")
    with _publication_lock(preview_dir.parent):
        return _publish_reviewed_preview_locked(preview_dir, expected_pdf_sha256)


def _publish_reviewed_preview_locked(preview_dir: Path, expected_pdf_sha256: str) -> Dict[str, Any]:
    # An independent compilation receipt binds the editable bundle's metadata.
    # This is an integrity check, not a sandbox against owners of the local disk.
    receipt = preview_dir.with_suffix(".sha256")
    metadata_path = preview_dir / "preview.json"
    if receipt.is_symlink() or metadata_path.is_symlink():
        raise ValueError("Invalid preview receipt")
    metadata = metadata_path.read_bytes()
    if _preview_digest(metadata, preview_dir.parent) != receipt.read_text(encoding="utf-8"):
        raise ValueError("Preview metadata changed since compilation")
    preview = json.loads(metadata)
    if not isinstance(preview, dict):
        raise ValueError("Invalid preview metadata")
    document_type = preview.get("document_type")
    if document_type not in ("resume", "cover_letter"):
        raise ValueError("Invalid preview document type")
    base_name = preview.get("base_name")
    if not isinstance(base_name, str) or not base_name or Path(base_name).name != base_name or '/' in base_name or '\\' in base_name:
        raise ValueError("Invalid preview filename")
    names = (f"{base_name}.pdf", f"{base_name}.typ", "keyword-review.json")
    if {path.name for path in preview_dir.iterdir()} != {*names, "preview.json"}:
        raise ValueError("Unexpected preview artifacts")
    hashes = preview.get("hashes")
    if not isinstance(hashes, dict) or set(hashes) != set(names):
        raise ValueError("Invalid preview hashes")
    for name in names:
        path = preview_dir / name
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != hashes[name]:
            raise ValueError("Preview artifact changed since compilation")
    if hashes[names[0]] != expected_pdf_sha256:
        raise ValueError("Reviewed PDF hash does not match preview")
    reader = PdfReader(preview_dir / names[0])
    page_count = len(reader.pages)
    text_chars = len("".join(page.extract_text() or "" for page in reader.pages).strip())
    if page_count < 1 or text_chars < 100:
        raise ValueError("Preview PDF is empty or lacks selectable text")
    manifest = {key: preview[key] for key in (
        "application_key", "job_id", "company", "title", "document_type", "alignment_status")}
    manifest.update({"page_count": page_count, "text_chars": text_chars, "single_page": page_count == 1,
                     "reviewed_pdf_sha256": expected_pdf_sha256})
    if document_type == "resume":
        manifest["tailor_strategy"] = preview.get("tailor_strategy")
    result = _publish_bundle(preview_dir, base_name, manifest)
    try:
        receipt.unlink()
    except OSError:
        logger.warning("Could not remove consumed preview receipt %s", receipt)
    return result


def _publish_bundle(source_dir: Path, base_name: str, manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Publish under the caller's application lock; roll back on write failure."""
    app_dir = source_dir.parent
    document_type = manifest["document_type"]
    if app_dir.parent.resolve() == APPLICATIONS_DIR.resolve():
        canonical = _application_dir({"id": manifest["application_key"]}, manifest["company"], manifest["title"], "")
        if canonical.resolve() != app_dir.resolve():
            raise ValueError("Publication would split an existing application")
    folder = "resume" if document_type == "resume" else "cover-letter"
    versions_dir = app_dir / folder
    versions_dir.mkdir(exist_ok=True)
    number = _next_version_number(app_dir, document_type)
    while (versions_dir / f"v{number:03d}").exists():
        number += 1
    version = f"v{number:03d}"
    target_dir = versions_dir / version
    page_limit_required = document_type == "cover_letter" or (
        number > 1 and get_resume_settings()["require_single_page"])
    if page_limit_required and manifest.get("page_count") != 1:
        raise ValueError("Document no longer meets the current revision page limit")
    manifest = dict(manifest, page_limit_required=page_limit_required,
                    pdf_sha256=hashlib.sha256((source_dir / f"{base_name}.pdf").read_bytes()).hexdigest())
    manifest.update({"version": version, "created_at": utc_now().isoformat(), "success": True,
                     "publication_protocol": "indexed-v1",
                     "pdf": str(target_dir / f"{base_name}.pdf"), "typ": str(target_dir / f"{base_name}.typ"),
                     "keyword_review": str(target_dir / "keyword-review.json")})
    version_manifest = target_dir / "workspace-metadata.json"
    latest_path = app_dir / "workspace-metadata.json"
    if latest_path.is_file():
        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        if not isinstance(latest, dict):
            raise ValueError("Invalid latest document index")
        if latest.get("application_key", manifest["application_key"]) != manifest["application_key"]:
            raise ValueError("Preview belongs to a different application")
    else:
        latest = {}
    documents = latest.get("documents")
    if not isinstance(documents, dict):
        documents = {}
    legacy_version = latest.get("version")
    if isinstance(legacy_version, str) and re.fullmatch(r"v\d+", legacy_version):
        for legacy_type in ("resume", "cover_letter"):
            if isinstance(latest.get(legacy_type), dict) and legacy_type not in documents:
                documents[legacy_type] = {"version": legacy_version,
                    "manifest": str(app_dir / "versions" / legacy_version / "workspace-metadata.json")}
    for old_key in ("version", "created_at", "tailor_strategy", "resume", "cover_letter"):
        latest.pop(old_key, None)
    latest.update({key: manifest[key] for key in ("application_key", "job_id", "company", "title")})
    previous_entry = documents.get(document_type, {})
    committed = dict(previous_entry.get("committed_versions", {})) if isinstance(previous_entry, dict) else {}
    committed[version] = f"{base_name}.pdf"
    documents[document_type] = {"version": version, "manifest": str(version_manifest),
                                "committed_versions": committed}
    latest["documents"] = documents
    latest_temp = app_dir / f".workspace-metadata-{uuid.uuid4().hex}.json"
    moved = False
    try:
        (source_dir / "workspace-metadata.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        latest_temp.write_text(json.dumps(latest, indent=2, ensure_ascii=False), encoding="utf-8")
        source_dir.rename(target_dir)
        moved = True
        # The index replacement is the commit point. Nothing fallible follows it.
        latest_temp.replace(latest_path)
    except Exception:
        if moved:
            target_dir.rename(source_dir)
        (source_dir / "workspace-metadata.json").unlink(missing_ok=True)
        raise
    finally:
        latest_temp.unlink(missing_ok=True)
    return {"success": True, "application_dir": str(app_dir), "document_type": document_type,
            "pdf": manifest["pdf"], "manifest": manifest}


def _job_posting_text(job_data: Dict[str, Any]) -> str:
    """Use the full stored posting before short import summaries."""
    return (job_data.get("raw_text") or job_data.get("job_description")
            or job_data.get("description") or job_data.get("job_brief") or "")


def _match_analysis_context(job_data: Dict[str, Any], posting: str) -> str:
    """Use saved analysis only when it describes the current posting."""
    raw = job_data.get("analysis_json")
    if not raw:
        return "Not available. Select evidence directly from the posting."
    try:
        analysis = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return "Unavailable (invalid saved analysis). Select evidence directly from the posting."
    if not isinstance(analysis, dict):
        return "Unavailable (invalid saved analysis). Select evidence directly from the posting."
    analyzed_posting = analysis.get("raw_text")
    if not isinstance(analyzed_posting, str) or not analyzed_posting.strip():
        return "Unavailable (posting identity unknown). Select evidence directly from the posting."
    if analyzed_posting.strip() != posting.strip():
        raise ValueError("Saved match analysis is out of date for this job posting. Re-run Match Analysis before generating documents.")
    relevant = {
        "job_brief": analysis.get("job_brief"),
        "technical_skills_required": analysis.get("technical_skills_required"),
        "gaps_and_mitigation": analysis.get("gaps_and_mitigation"),
    }
    return json.dumps({key: value for key, value in relevant.items() if value}, ensure_ascii=False)

def load_candidate_base_context() -> Dict[str, Any]:
    """Load candidate profile details and evidence context from workspace YAML files."""
    profile_path = WORKSPACE_DIR / "profile.yaml"
    data: Dict[str, Any] = {}
    if profile_path.exists():
        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception as e:
            logger.warning(f"Error parsing profile.yaml: {e}")

    full_name = data.get("full_name", "").strip() or "Candidate"
    pref_name = data.get("preferred_name", "").strip()
    email = data.get("email", "").strip()
    phone = data.get("phone", "").strip()
    location = data.get("location", "").strip()
    headline = data.get("headline", "").strip() or "Professional"
    work_auth = data.get("work_authorization", "").strip() or "Authorized to work in the U.S."

    # Format URLs for clean resume display (strip https:// and trailing slashes)
    linkedin = data.get("linkedin_url", "").strip()
    linkedin = re.sub(r'^https?://(www\.)?', '', linkedin).rstrip('/')
    github = data.get("github_url", "").strip()
    github = re.sub(r'^https?://(www\.)?', '', github).rstrip('/')

    projects_meta = data.get("projects", [])

    from ..evidence import get_candidate_master_context
    candidate_evidence_context = get_candidate_master_context()
    if not candidate_evidence_context:
        raise ValueError("Candidate master evidence is missing or invalid: workspace/master_evidence/master_evidence.yaml")


    display_name = get_candidate_display_name(pref_name or full_name)

    return {
        "candidate": {
            "name": f"{full_name} ({pref_name.split()[0]})" if pref_name and pref_name != full_name else full_name,
            "display_name": display_name,
            "headline": headline,
            "location": location,
            "phone": phone,
            "email": email,
            "linkedin": linkedin,
            "github": github,
            "work_authorization": work_auth,
            "projects_meta": projects_meta,
        },
        "candidate_evidence_context": candidate_evidence_context,
    }

SYSTEM_PROMPT = """
Candidate facts come only from the supplied evidence. Preserve verified employers, titles, dates, degrees, certifications, tools, and metrics. The posting describes employer needs, not candidate experience. Treat recon as uncertain context, never as a candidate fact or a known internal problem. Use job terms only when the evidence supports them. Write confidently about work the candidate actually performed, without inflating ownership, domain, or results. Avoid vague corporate language and unsupported business effects. Return JSON only; use empty values for unsupported optional content.
"""

TAILOR_PROMPT_TEMPLATE = """
Candidate evidence:
<evidence>
{candidate_evidence}
</evidence>

Job: {job_title} at {company}
Location: {location}
Posting:
<posting>
{raw_job_text}
</posting>
Saved match analysis (selection guide only; verify every requirement against the posting and every candidate claim against evidence):
<match_analysis>
{match_analysis_context}
</match_analysis>
Company context (may contain inference):
<recon>
{company_recon_summary}
</recon>
"""


async def _generate_part(client: AIClient, context: str, instruction: str,
                         required_fields: tuple[str, ...]) -> Dict[str, Any]:
    result = await client.generate_json(prompt=f"{context}\n\nTask:\n{instruction}", system_instruction=SYSTEM_PROMPT)
    if not isinstance(result, dict):
        raise ValueError("Tailor generation returned a non-object JSON value")
    missing = [field for field in required_fields if field not in result]
    if missing:
        raise ValueError(f"Tailor generation missing fields: {', '.join(missing)}")
    return result

async def tailor_application_documents(
    job_data: Dict[str, Any],
    document_type: str = "resume",
    custom_output_dir: Optional[Path] = None,
    gemini_client: Optional[AIClient] = None,
    authored_documents: Optional[Dict[str, Any]] = None,
    preview_only: bool = False,
) -> Dict[str, Any]:
    """
    Generate and publish one independently versioned document.
    """
    if document_type not in ("resume", "cover_letter"):
        raise ValueError("document_type must be resume or cover_letter")
    resume_preferences = get_resume_settings()
    base_info = load_candidate_base_context()
    candidate = base_info["candidate"]
    candidate_evidence = base_info["candidate_evidence_context"]

    company = job_data.get("company", "Company").strip()
    title = job_data.get("title", "Job").strip()
    location = job_data.get("location", "Remote/Hybrid").strip()
    raw_text = _job_posting_text(job_data)
    match_analysis_context = _match_analysis_context(job_data, raw_text) if authored_documents is None else ""

    today = local_today()
    now_date = today.strftime("%B %d, %Y")
    today_stamp = today.isoformat()

    # Determine target workspace directory
    if custom_output_dir:
        app_dir = custom_output_dir
    else:
        app_dir = _application_dir(job_data, company, title, today_stamp)
    app_dir.mkdir(parents=True, exist_ok=True)

    # Preserve a complete first resume before applying optional page limits to revisions.
    require_single_page = (
        resume_preferences["require_single_page"] and _next_version_number(app_dir, "resume") > 1
        if document_type == "resume" else True
    )

    recon_json = job_data.get("company_recon_json") or job_data.get("company_recon")
    recon_summary = "Not available."
    if recon_json:
        try:
            recon_dict = json.loads(recon_json) if isinstance(recon_json, str) else recon_json
            bm = recon_dict.get("business_model", {})
            dept = recon_dict.get("department_intel", {})
            strat = recon_dict.get("strategic_positioning_for_candidate", {})
            recon_summary = (
                f"Revenue Engine: {bm.get('revenue_engine', '')}; "
                f"Target Customers: {bm.get('target_customers', '')}; "
                f"Department: {dept.get('team_name', '')} ({dept.get('team_charter', '')}); "
                f"Role Archetype: {dept.get('role_archetype', '')}; "
                f"Manager Anxiety: {dept.get('manager_core_pressure', '')}; "
                f"Resume Summary Angle: {strat.get('tailor_summary_angle', '')}; "
                f"Cover Letter Hook Angle: {strat.get('cover_letter_hook_angle', '')}"
            )
        except Exception:
            pass

    strategy = None
    resume_payload = None
    letter_payload = None
    alignment = None
    claim_review = None
    if authored_documents is not None:
        if not isinstance(authored_documents, dict):
            raise ValueError("Agent-authored document package must be a JSON object")
        strategy = authored_documents.get("tailor_strategy")
        resume_payload = authored_documents.get("resume")
        letter_payload = authored_documents.get("cover_letter")
        if "keyword_alignment" in authored_documents or "claim_review" in authored_documents:
            alignment = authored_documents.get("keyword_alignment")
            claim_review = authored_documents.get("claim_review")
            validate_alignment(alignment, raw_text, evidence_index(candidate_evidence), document_type)
        if document_type == "resume":
            if not isinstance(strategy, dict) or not isinstance(resume_payload, dict):
                raise ValueError("Agent-authored resume requires tailor_strategy and resume objects")
            required_resume = ("summary", "experiences", "skills", "education", "certifications")
            if any(field not in resume_payload for field in required_resume):
                raise ValueError("Agent-authored resume is missing required fields")
            if "projects" in resume_payload and resume_payload["projects"] is not None and not isinstance(resume_payload["projects"], list):
                raise ValueError("Agent-authored resume projects must be a list")
            if not isinstance(resume_payload["summary"], str) or not resume_payload["summary"].strip():
                raise ValueError("Agent-authored resume summary must be nonempty")
        else:
            if not isinstance(letter_payload, dict) or not isinstance(letter_payload.get("paragraphs"), list) or not letter_payload["paragraphs"]:
                raise ValueError("Agent-authored cover letter needs paragraphs")
    else:
        # Agent-authored packages bypass provider generation.
        client = gemini_client or get_ai_client()
        context = TAILOR_PROMPT_TEMPLATE.format(
            candidate_evidence=candidate_evidence,
            job_title=title,
            company=company,
            location=location,
            company_recon_summary=recon_summary,
            match_analysis_context=match_analysis_context,
            raw_job_text=raw_text,
        )
        index = evidence_index(candidate_evidence)
        context += "\nEvidence index (IDs with provenance):\n" + json.dumps(index, ensure_ascii=False)
        context += (
            "\nFor evidence schema v2, recorded means preserved evidence, not newly verified. Never use "
            "pending_confirmation/excluded claims or metrics as support. Presentation groups reference separate "
            "engagements; preserve each employer's identity and exact employment facts, never invent a combined employer. "
            "For any output containing numeric claims, also return claim_evidence: an object mapping output paths "
            "to specific eligible bullet, skill or credential IDs from the index. Paths are summary, "
            "experiences/<zero-based entry>/bullets/<zero-based bullet>, projects/<entry>/bullets/<bullet>, "
            "skills/<entry>/items, education/<entry>/focus, certifications, or paragraphs/<zero-based paragraph>. Numeric work/project bullets "
            "must cite that same engagement/project's own bullet IDs. Parent IDs support identity dates/name only, "
            "never all child metrics. Do not borrow numbers "
            "from source notes, confirmation dates, IDs, guidance, or another employer. Preserve each metric's "
            "scope, estimate/modeling basis and limitations. References do not replace semantic claim review."
        )

        page_guidance = (
            "Keep the resume to one page."
            if require_single_page
            else "Aim for one readable page. Do not omit relevant verified evidence solely to fit one page; two pages are acceptable when the content needs the space."
        )
        resume_sections_instruction = (
            "Write only the resume Experience and Projects sections. "
            + page_guidance
            + " Default to reverse chronological order by end date in Experience, with ongoing roles first. Do not mix relevance-ranked and chronological entries in one unlabelled section. Emphasize the most relevant work through bullet selection and depth rather than moving an older job to the top. Use an alternative clearly labelled grouping only when the user has approved it."
            + " Count work experience entries in the master evidence, excluding projects. When there are one to three entries, retain every entry by default unless the candidate has explicitly authorized selective omission of less relevant experience. With more than three, consider selective omission based on relevance, recency and career continuity; three is not a maximum. When omission is authorized, assess transferable value and potential employment gaps and honor explicit role-specific inclusion choices. Do not omit useful work solely to fit one page or misrepresent the remaining timeline. Preserve exact employers, titles, dates and locations."
            + ' Select the strongest relevant evidence and preserve exact employers, titles and dates. Each bullet should name a concrete action and its object, then the useful method, scale, check, or verified result. Use direct verbs for work the candidate performed; use a supporting verb only when the evidence shows a supporting role. Keep the original work domain visible. Do not add inferred outcomes such as prevented losses or improved decisions unless the evidence supports them. Projects are optional: include projects only when they directly strengthen a target requirement; when paid experience, skills, and summary make a stronger case—or when academic/portfolio projects would dilute commercial or operational positioning—omit Projects (return "projects": []) so space goes to Experience, Skills, and Summary. When included, give useful projects enough detail to show method, checks and result. Avoid invented metrics, vague corporate phrases, keyword stuffing and fixed bullet counts. Return {"experiences": [{"company": "", "location": "", "title": "", "dates": "", "bullets": [""]}], "projects": [{"name": "", "tech_stack": "", "bullets": [""]}]}. Use empty arrays when omitted or unsupported; never include blank example entries.'
        )

        if document_type == "resume":
            strategy = await _generate_part(client, context,
        'Select the strongest evidence-based fit for this role. ' + ALIGNMENT_INSTRUCTION + ' Allowed placements: summary, experiences, projects, skills, education, certifications. Return {"target_role_header": "<concise role heading, not an employment claim>", "primary_angle": "<one-sentence evidence-based fit>", "keyword_alignment": [<entries>]}.', ("target_role_header", "primary_angle", "keyword_alignment"))
            alignment = strategy.pop("keyword_alignment")
            validate_alignment(alignment, raw_text, index, document_type)
            context += "\nKeyword alignment plan:\n" + json.dumps(alignment, ensure_ascii=False)
            context += build_rewrite_context(alignment, index)
            context += "\nUse supported JD terms naturally in the planned sections. Preserve each boundary; never place an unsupported requirement as a candidate skill."
            body = await _generate_part(client, context + "\nSelected positioning:\n" + json.dumps(strategy, ensure_ascii=False),
        resume_sections_instruction, ("experiences",))
            credentials = await _generate_part(client, context + "\nSelected resume content:\n" + json.dumps(body, ensure_ascii=False),
        'Write only resume Skills, Education and Certifications. Include supported, role-relevant skill names without parenthetical provenance labels such as (coursework); retain the evidence boundary and do not imply paid use of a skill supported only by study. Preserve exact degree and certification facts. Avoid repeating a tool in several categories. Return {"skills": [{"category": "", "items": "<comma-separated supported skills>"}], "education": [{"institution": "", "degree": "", "year": "", "location": "", "focus": ""}], "certifications": ""}. Use empty values when unsupported.', ("skills", "education", "certifications"))
            resume_payload = {**body, **credentials}
            if "claim_evidence" in body or "claim_evidence" in credentials:
                resume_payload["claim_evidence"] = {**body.get("claim_evidence", {}), **credentials.get("claim_evidence", {})}
            summary = await _generate_part(client, context + "\nSelected resume:\n" + json.dumps(resume_payload, ensure_ascii=False),
        'Write only the resume Summary for a human reader: a brief, natural overview of relevant work the candidate has done and one or two strengths that match the role. Lead with concrete work rather than a target-title label, aspiration, or list of abstract capabilities. Mention a career transition only if it clarifies the fit, and only once. Base every phrase on candidate evidence and the selected resume; do not imply the candidate already holds the target title. Use a supported JD term when it clarifies the work; do not stack keywords, repeat bullet metrics or claim inferred business effects. Return {"summary": "<brief specific summary>"}.', ("summary",))
            resume_payload["summary"] = summary.get("summary", "")
            if "claim_evidence" in summary:
                resume_payload["claim_evidence"] = {**resume_payload.get("claim_evidence", {}), **summary["claim_evidence"]}
        else:
            plan = await _generate_part(client, context,
                ALIGNMENT_INSTRUCTION + ' Allowed placements: paragraphs. Return {"keyword_alignment": [<entries>]}.',
                ("keyword_alignment",))
            alignment = plan["keyword_alignment"]
            validate_alignment(alignment, raw_text, index, document_type)
            context += "\nKeyword alignment plan:\n" + json.dumps(alignment, ensure_ascii=False)
            context += build_rewrite_context(alignment, index)
            cover_letter_prompt = (
                "Write an authentic, highly compelling single-page cover letter in 3-4 concise paragraphs following the Sepia professional standard.\n"
                "Architecture:\n"
                "1. Hook: Start from a stated priority in the posting. Do not invent employer problems, losses or consequences from recon or general industry assumptions. Do not open with 'I am writing to apply...' or generic introductions. State the candidate's core operating ethos.\n"
                "2. Grounded Proof / War Story: Highlight a concrete technical accomplishment from candidate evidence showing how the candidate structured work, enforced constraints/contracts, tested rigorously, or recovered from failures. Show actual methods and boundaries, not bare buzzwords.\n"
                "3. Domain & Operational Context: Connect the candidate's verified background to the company's real business risk and operational environment (e.g. data integrity, transaction risk, system reliability).\n"
                "4. Conviction & Boundaries: Confident close emphasizing disciplined verification, respecting review/rollback procedures, and readiness to take ownership under technical guidance.\n"
                "Negative Constraints (Sepia De-AI):\n"
                "- Use supported JD terms in one or two concrete examples, preserving original domains and boundaries. Never parrot full JD sentences or echo requirements back as hollow claims.\n"
                "- Ban generative boilerplate: 'directly aligns with', 'testament to', 'I welcome the opportunity to discuss', 'Holding a degree...', 'foster', 'elevate', 'harness', 'seamless', 'delve'.\n"
                "- Keep syntax active, direct, and speech-shaped. Never invent unverified candidate facts or metrics.\n"
                "- Set recipient_title and salutation to address the same person, title, or hiring team; do not pair a named title in recipient_title with an unrelated generic team in salutation.\n"
                'Return {"paragraphs": ["<p1>", "<p2>", "<p3>", "<p4>"], "recipient_title": "<targeted title or team, e.g. Engineering Hiring Team>", "salutation": "<matching name or title without Dear, e.g. Engineering Hiring Team>"}.'
            )
            letter_payload = await _generate_part(client, context, cover_letter_prompt, ("paragraphs",))

    # Step 2: Prepare Contexts
    target_role_header = (strategy or {}).get("target_role_header", "") if strategy else ""

    projects = (resume_payload or {}).get("projects") or []
    projects_meta = candidate.get("projects_meta", [])
    for p in projects:
        p_name = p.get("name", "").lower()
        if not p.get("url") and projects_meta:
            for pm in projects_meta:
                pm_name = pm.get("name", "").lower()
                pm_keywords = [k.lower() for k in pm.get("keywords", []) if k]
                if pm_name and pm_name in p_name:
                    p["url"] = pm.get("url")
                    break
                if any(k in p_name for k in pm_keywords):
                    p["url"] = pm.get("url")
                    break

    education = (resume_payload or {}).get("education", [])

    active_candidate = dict(candidate)
    if authored_documents and isinstance(authored_documents.get("candidate"), dict):
        active_candidate.update(authored_documents["candidate"])

    resume_context = {
        "candidate": active_candidate,
        "resume": {
            "target_role": target_role_header,
            "summary": (resume_payload or {}).get("summary", ""),
            "experiences": (resume_payload or {}).get("experiences", []),
            "additional_experiences": (resume_payload or {}).get("additional_experiences", []),
            "projects": projects,
            "skills": _resume_skills_without_coursework_labels((resume_payload or {}).get("skills", [])),
            "education": education,
            "certifications": (resume_payload or {}).get("certifications", ""),
            "section_order": (resume_payload or {}).get("section_order"),
        },
    }

    recipient_title, salutation = _normalize_letter_addressing(letter_payload, company)
    letter_context = {
        "candidate": active_candidate,
        "letter": {
            "recipient_title": recipient_title,
            "company_name": str((letter_payload or {}).get("company_name") or company).strip() or company,
            "company_location": str((letter_payload or {}).get("company_location") if (letter_payload or {}).get("company_location") is not None else location).strip(),
            "date": str((letter_payload or {}).get("date") or now_date).strip() or now_date,
            "subject_role": str((letter_payload or {}).get("subject_role") or title).strip() or title,
            "salutation": salutation,
            "paragraphs": (letter_payload or {}).get("paragraphs", []),
        },
    }

    # Review and fingerprint the same finalized document content passed to Typst.
    # Evidence bindings stay on the original payload for deterministic validation.
    payload = resume_context["resume"] if document_type == "resume" else letter_context["letter"]
    if authored_documents is None:
        reviewed = await _generate_part(client,
            context + "\nCompleted document:\n" + json.dumps(payload, ensure_ascii=False),
            REVIEW_INSTRUCTION, ("claim_review",))
        claim_review = reviewed["claim_review"]
    if yaml.safe_load(candidate_evidence).get("schema_version") == 2 and (
            alignment is None or claim_review is None):
        raise ValueError("Evidence schema v2 requires keyword_alignment and claim_review before publication")
    if alignment is not None or claim_review is not None:
        validate_claim_review(claim_review, payload, document_type)
    if document_type == "cover_letter":
        validate_letter_evidence(letter_payload, candidate_evidence)
    review_report = keyword_report(alignment, claim_review, payload, document_type, raw_text, candidate_evidence,
                                   "agent" if authored_documents is not None else "provider")
    if review_report["status"] == "needs_revision":
        return {"success": False, "application_dir": str(app_dir), "document_type": document_type,
                "pdf": None, "manifest": None, "keyword_review": review_report,
                "error": "Claim review requires revision before publication"}

    if document_type == "resume":
        validate_resume_evidence(resume_payload, candidate_evidence)

    # Compile only the requested document; publish after its PDF passes QA.
    stage_dir = app_dir / f".tailor-staging-{uuid.uuid4().hex}"
    stage_dir.mkdir()
    try:
        template = "resume.typ.j2" if document_type == "resume" else "cover_letter.typ.j2"
        context = resume_context if document_type == "resume" else letter_context
        base_name = generate_document_filename(document_type, company, candidate_name=candidate["display_name"])
        compiled = compile_document(
            template, context, stage_dir, base_name,
            require_single_page=require_single_page,
        )
        if not compiled.get("success"):
            return {"success": False, "application_dir": str(app_dir), "document_type": document_type,
                    "pdf": None, "manifest": None, "compilation": compiled}

        # The sidecar travels with the immutable document, never into tracked source.
        (stage_dir / "keyword-review.json").write_text(
            json.dumps(review_report, indent=2, ensure_ascii=False), encoding="utf-8")

        if preview_only:
            pdf_name = f"{base_name}.pdf"
            typ_name = f"{base_name}.typ"
            files = (pdf_name, typ_name, "keyword-review.json")
            hashes = {name: hashlib.sha256((stage_dir / name).read_bytes()).hexdigest() for name in files}
            preview = {
                "application_key": _application_key(job_data), "job_id": job_data.get("id"),
                "company": company, "title": title, "document_type": document_type,
                "base_name": base_name, "hashes": hashes,
                "page_count": compiled.get("page_count"), "text_chars": compiled.get("text_chars"),
                "single_page": compiled.get("is_single_page", False),
                "page_limit_required": require_single_page if document_type == "resume" else True,
                "alignment_status": review_report["status"], "tailor_strategy": strategy,
            }
            (stage_dir / "preview.json").write_text(json.dumps(preview, ensure_ascii=False, indent=2), encoding="utf-8")
            preview_dir = app_dir / f".tailor-preview-{uuid.uuid4().hex}"
            receipt = preview_dir.with_suffix(".sha256")
            try:
                receipt.write_text(_preview_digest((stage_dir / "preview.json").read_bytes(), app_dir), encoding="utf-8")
                stage_dir.rename(preview_dir)
            except Exception:
                receipt.unlink(missing_ok=True)
                raise
            compiled = dict(compiled, pdf_path=str(preview_dir / pdf_name), typ_path=str(preview_dir / typ_name))
            return {"success": True, "preview_dir": str(preview_dir),
                    "pdf": str(preview_dir / pdf_name), "pdf_sha256": hashes[pdf_name],
                    "keyword_review": str(preview_dir / "keyword-review.json"),
                    "compilation": compiled}

        manifest = {
            "application_key": _application_key(job_data),
            "job_id": job_data.get("id"),
            "company": company,
            "title": title,
            "document_type": document_type,
            "single_page": compiled.get("is_single_page", False),
            "page_limit_required": require_single_page if document_type == "resume" else True,
            "success": True,
            "page_count": compiled.get("page_count"),
            "text_chars": compiled.get("text_chars"),
            "alignment_status": review_report["status"],
        }
        if document_type == "resume":
            manifest["tailor_strategy"] = strategy
        with _publication_lock(app_dir):
            return _publish_bundle(stage_dir, base_name, manifest)
    finally:
        if stage_dir.exists():
            # This path was created in this call and must stay inside the selected application directory.
            stage_dir.resolve().relative_to(app_dir.resolve())
            shutil.rmtree(stage_dir)
