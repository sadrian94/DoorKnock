"""Read the local plan and cached discovery picks without contacting providers."""
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import clock
from app.config import get_db_path
from app.services.cadence import schedules
from app.services.daily_plan import daily_plan
from app.services.discovery_inbox import inbox
from app.services.shortlist import daily_shortlist


def read_plan(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        roles = daily_shortlist(db, set())
        plan = daily_plan(schedules(db), roles["ranked"])
        result = dict(**plan, timezone=clock.get_time_settings()["timezone"], ranking="saved fit",
                      needs_review=len(roles["review"]))
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"discovery_search", "discovery_leads", "discovery_sources", "discovery_dismissals"} <= tables:
            return dict(**result, discovery=None)
        snapshot = inbox(view="picks", connection=db)
        fields = ("company", "title", "location", "job_url", "new_today", "remote_status", "posted_day", "reasons")
        result["discovery"] = dict(
            **snapshot["summary"], active=snapshot["counts"]["active"],
            daily=snapshot["search"].daily, checked_sources=len(snapshot["checks"]),
            failed_sources=sum(bool(c["error"]) for c in snapshot["checks"]),
            recommendations=[{key: lead[key] for key in fields} for lead in snapshot["items"]],
        )
        return result
    finally:
        db.close()


if __name__ == "__main__":
    try:
        print(json.dumps(read_plan(get_db_path())))
    except sqlite3.Error:
        sys.exit("Local records unavailable. Check the checkout and database before planning.")
