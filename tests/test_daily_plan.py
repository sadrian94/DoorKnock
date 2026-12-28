from datetime import datetime
import sqlite3

import pytest

from app.database import get_db, init_db
from app.services.daily_plan import daily_plan
from scripts.daily_plan import read_plan

NOW = datetime.fromisoformat("2026-01-02T20:00:00-06:00")
DAY = NOW.date().isoformat()


def task(job, kind="followup", day=DAY, due=None, start=None):
    return dict(application_id="app-" + job, job_id=job, title="Role", company="Example", kind=kind,
                state="due", date=day, due_date=due, interview=dict(starts_at=start))


def role(job):
    return dict(job_id=job, company="Example", title="Role", issues=[], fit=80, missing=["pay"])


def test_order_preserves_all_deadlines_and_elapsed_time_does_not_mean_completion():
    tasks = [task("late", day="2025-12-28"), task("b", "assessment", due=DAY),
             task("a", "interview", due=DAY, start="2026-01-03T03:30:00Z"),
             task("c", "interview", due=DAY, start="2026-01-03T01:30:00Z"),
             task("d", "assessment", due="2026-01-05")]
    result = daily_plan(tasks, [role("more")], NOW)
    assert result["day"] == DAY and result["remaining"] == 1
    assert [s["job_id"] for s in result["steps"]] == ["c", "a", "b", "d"]
    assert result["steps"][0]["action"] == "Check interview record"
    assert result["steps"][1]["action"] == "Prepare for interview"
    assert result == daily_plan(reversed(tasks), [], NOW)


@pytest.mark.parametrize("start", [None, "2026-01-02", "2026-01-02T18:00:00", "unknown"])
def test_missing_or_ambiguous_times_never_imply_an_elapsed_interview(start):
    step = daily_plan([task("meeting", "interview", due=DAY, start=start)], [], NOW)["steps"][0]
    assert step["starts_at"] is None and step["action"] == "Prepare for interview"


def test_due_first_deduplicated_without_unreviewed_roles_or_future_tasks():
    tasks = [task("a"), task("a"), task("b", "record_review", day=None), task("x", day="2026-01-03"),
             task("z", "closed"), dict(task("p"), state="paused")]
    roles = [role("a"), dict(role("c"), issues=["shared_link"]), dict(role("d"), fit=None), role("ok")]
    result = daily_plan(tasks, roles, NOW)
    assert [s["job_id"] for s in result["steps"]] == ["a", "b", "ok"]
    assert result["steps"][-1]["missing"] == ["pay"]
    assert result["remaining"] == 0
    assert daily_plan([], [], NOW)["steps"] == []


def test_missing_database_never_created_and_plan_does_not_write(tmp_path):
    path = tmp_path / "test.db"
    with pytest.raises(sqlite3.OperationalError):
        read_plan(path)
    assert not path.exists()
    init_db(path)
    with get_db(path) as db:
        db.execute("""INSERT INTO jobs (id, title, company, job_url, suitability_score, status)
                      VALUES ('demo', 'Role', 'Sample', 'https://example.org/opportunity', 75, 'saved')""")
        db.commit()
        before = list(db.iterdump())
        result = read_plan(path)
        assert result["steps"][0]["job_id"] == "demo"
        assert list(db.iterdump()) == before
