"""Print a local plan for chat without initialising a database or importing personal profiles."""
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import clock
from app.config import get_db_path
from app.services.cadence import schedules
from app.services.daily_plan import daily_plan
from app.services.shortlist import daily_shortlist


def read_plan(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        roles = daily_shortlist(db, set())
        plan = daily_plan(schedules(db), roles["ranked"])
        return dict(**plan, timezone=clock.get_time_settings()["timezone"], ranking="saved fit",
                    needs_review=len(roles["review"]))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        print(json.dumps(read_plan(get_db_path())))
    except sqlite3.Error:
        sys.exit("Local records unavailable. Check the checkout and database before planning.")
