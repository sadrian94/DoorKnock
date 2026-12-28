"""Read-only suggestions from confirmed schedules and already ranked saved jobs."""
from datetime import datetime

from .. import clock

LABELS = {
    "interview": "Prepare for interview",
    "assessment": "Review assessment",
    "interview_review": "Confirm interview outcome",
    "thank_you": "Prepare a thank-you note",
    "followup": "Plan follow-up",
    "status_check": "Check application status",
    "record_review": "Review timeline",
}


def daily_plan(scheduled, ranked, now=None):
    now = now or clock.local_now()
    today = now.date().isoformat()
    tasks = []
    for item in scheduled:
        kind, day, due = item["kind"], item["date"], item["due_date"]
        if kind not in LABELS or item["state"] in ("paused", "closed") or (day and day > today):
            continue
        deadline = kind in ("interview", "assessment") and bool(due)
        start = (item.get("interview") or {}).get("starts_at") if kind == "interview" else None
        try:
            parsed = datetime.fromisoformat(start) if start else None
        except (TypeError, ValueError):
            parsed = None
        if parsed is None or parsed.tzinfo is None:
            # Do not interpret a legacy wall time in the machine's timezone.
            start, instant = None, float("inf")
        else:
            instant = parsed.timestamp()
        action = LABELS[kind]
        if kind == "interview" and (instant <= now.timestamp() or (due and due < today)):
            action = "Check interview record"
        if kind == "assessment" and due and due < today:
            action = "Check assessment status"
        if item.get("status_review_required"):
            action = "Review follow-up history"
        # Protect preparation windows, then order ordinary reminders by date.
        order = (0 if deadline else 1, (due if deadline else day) or "9999-12-31",
                 instant, list(LABELS).index(kind), item["company"].casefold(),
                 item["title"].casefold(), item["application_id"])
        tasks.append((order, dict(job_id=item["job_id"], company=item["company"], title=item["title"],
                                  kind=kind, action=action, date=day, deadline=due if deadline else None,
                                  starts_at=start)))
    steps = []
    seen = set()
    for _, task in sorted(tasks, key=lambda pair: pair[0]):
        if task["job_id"] not in seen:
            steps.append(task)
            seen.add(task["job_id"])
    # Reserve all deadlines even on busy days. Fill up to three slots with saved roles.
    limit = max(3, sum(bool(step["deadline"]) for step in steps))
    selected = steps[:limit]
    for role in ranked:
        if len(selected) >= limit:
            break
        if role["job_id"] in seen or role["issues"] or role["fit"] is None:
            continue
        seen.add(role["job_id"])
        selected.append(dict(job_id=role["job_id"], company=role["company"], title=role["title"],
                             kind="saved", action="Check posting details" if role["missing"] else "Review application readiness",
                             fit=role["fit"], missing=role["missing"]))
    return dict(day=today, steps=selected, remaining=max(0, len(steps) - limit))
