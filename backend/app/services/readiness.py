"""Read-only, local preparation checks. Never return profile values or site URLs."""
from urllib.parse import urlsplit

from ..config import WORKSPACE_DIR
from ..database import get_db
from .answer_memory import direct, parse_profile
from .cadence import visible_event
from .posting import posting_key, valid_destination

PROFILE = WORKSPACE_DIR / "profile.yaml"
CONTACT = {
    "first_name": "First name",
    "last_name": "Last name",
    "email": "Email",
    "phone": "Phone",
}
US_QUESTIONS = {
    "authorization": "Are you authorized to work for any employer in the US?",
    "sponsorship": "Will you require future employer sponsorship in the US?",
}


def contact_checks():
    # The actual form URL is unknown until navigation. Exclude SITE answers.
    try:
        profile = parse_profile(PROFILE.read_bytes())
    except (OSError, ValueError):
        return None

    def gaps(questions, country=None):
        return [key for key, label in questions.items()
                if direct(profile, label, "", country)["level"] != "L1"]

    return {"contact_gaps": gaps(CONTACT), "us_gaps": gaps(US_QUESTIONS, "US")}


def _links(job):
    return {posting_key(value) for value in (job["job_url"], job["application_url"])
            if value and valid_destination(value)}


def check(job_id):
    with get_db() as conn:
        job = conn.execute("SELECT job_url, application_url FROM jobs WHERE id=?", (job_id,)).fetchone()
        if job is None:
            return None
        destination = job["application_url"] or job["job_url"] or ""
        keys = _links(job)
        previous = False
        related = set()
        # Restrict the join to actual submission records. Contacting an employer,
        # a stage label, or two roles with the same title cannot prove submission.
        rows = conn.execute("""
            SELECT j.id, j.job_url, j.application_url, a.applied_date, t.metadata
            FROM applications a JOIN jobs j ON j.id=a.job_id
            LEFT JOIN timeline_events t ON t.application_id=a.id AND t.event_type='application_submitted'
            WHERE NULLIF(TRIM(a.applied_date),'') IS NOT NULL OR t.id IS NOT NULL
        """)
        for row in rows:
            if not (row["applied_date"] or "").strip() and not visible_event(row):
                continue
            if row["id"] == job_id:
                previous = True
            elif keys.intersection(_links(row)):
                related.add(row["id"])
    return {
        "profile": contact_checks(),
        "host": urlsplit(destination).hostname if valid_destination(destination) else None,
        "submitted": previous,
        "related_job_ids": sorted(related),
    }
