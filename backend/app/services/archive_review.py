"""Align job archive flags only after explicit review. Never change application history."""
from uuid import uuid4

from ..clock import local_today, utc_now
from ..database import get_db
from .cadence import _metadata, recorded_day, visible_event

OUTCOMES = {'rejected', 'withdrawn', 'offer_accepted', 'offer_declined', 'ghosted'}
ACTIVE_STATUSES = {'saved', 'ready', 'applied', 'in_progress'}


class ReviewConflict(Exception):
    pass


def closure_days(conn, today):
    """Only dated, visible closing events. Older naive timestamps stay unknown."""
    days = {}
    for row in conn.execute("""
        SELECT application_id, event_type, to_stage, occurred_at, metadata
        FROM timeline_events
        WHERE (event_type='stage_change' AND to_stage='closed') OR event_type='stage_updated'
    """):
        if not visible_event(row):
            continue
        stage = row['to_stage'] or _metadata(dict(row)).get('to_stage')
        if stage == 'closed':
            day = recorded_day(row)
            if day and day <= today:
                key = row['application_id']
                days[key] = max(days.get(key, ''), day.isoformat())
    return days


def review_item(app, closed_on):
    stage, status, outcome = app['current_stage'], app['status'], app['outcome']
    issues = []
    if stage == 'closed' and not (outcome or '').strip():
        issues.append('Closing outcome missing')
    if (stage == 'closed') != (status == 'archived'):
        issues.append('Stage and archive status disagree')
    if not issues:
        return None
    eligible = stage == 'closed' and outcome in OUTCOMES and status in ACTIVE_STATUSES
    return {
        'application_id': app['id'], 'job_id': app['job_id'], 'company': app['company'],
        'title': app['title'], 'issues': issues, 'stage': stage, 'status': status,
        'outcome': outcome, 'closed_on': closed_on, 'can_archive': eligible,
        'application_version': app['application_version'], 'job_version': app['job_version'],
    }


def latest_batch(conn):
    # A read-only inspection may run before startup has installed the new table.
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='archive_repairs'").fetchone():
        return None
    latest = conn.execute("""SELECT batch_id, batch_size, repaired_at FROM archive_repairs
                             WHERE undone_at IS NULL ORDER BY rowid DESC LIMIT 1""").fetchone()
    if not latest:
        return None
    rows = conn.execute("""
        SELECT j.company, j.title, r.previous_status
        FROM archive_repairs r JOIN jobs j ON j.id=r.job_id
        JOIN applications a ON a.id=r.application_id AND a.job_id=r.job_id
        WHERE r.batch_id=? AND r.undone_at IS NULL AND a.current_stage='closed'
          AND a.outcome=r.outcome AND a.updated_at=r.application_version
          AND j.status='archived' AND j.updated_at=r.repaired_at
        ORDER BY r.rowid
    """, (latest['batch_id'],)).fetchall()
    if len(rows) != latest['batch_size']:
        return None
    return {**dict(latest), 'items': [dict(row) for row in rows]}


def archive(items):
    if len({item.application_id for item in items}) != len(items):
        raise ReviewConflict
    with get_db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        batch = str(uuid4())
        now = utc_now().isoformat()
        closed = closure_days(conn, local_today())
        for item in items:
            if (item.status not in ACTIVE_STATUSES or item.outcome not in OUTCOMES
                    or item.closed_on != closed.get(item.application_id)):
                raise ReviewConflict
            change = conn.execute("""
                UPDATE jobs SET status='archived', updated_at=?
                WHERE id=? AND status=? AND updated_at=? AND EXISTS (
                    SELECT 1 FROM applications WHERE job_id=jobs.id AND id=?
                    AND current_stage='closed' AND outcome=? AND updated_at=?)
            """, (now, item.job_id, item.status, item.job_version, item.application_id,
                  item.outcome, item.application_version))
            if change.rowcount != 1:
                raise ReviewConflict
            conn.execute("""
                INSERT INTO archive_repairs (batch_id,batch_size,application_id,job_id,
                    previous_status,outcome,application_version,repaired_at)
                VALUES (?,?,?,?,?,?,?,?)
            """, (batch, len(items), item.application_id, item.job_id, item.status,
                  item.outcome, item.application_version, now))
        conn.commit()
        return {'batch_id': batch, 'count': len(items)}


def undo(batch_id):
    with get_db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        batch = latest_batch(conn)
        if not batch or batch['batch_id'] != batch_id:
            raise ReviewConflict
        now = utc_now().isoformat()
        for row in conn.execute('SELECT job_id,previous_status FROM archive_repairs WHERE batch_id=?', (batch_id,)):
            conn.execute('UPDATE jobs SET status=?, updated_at=? WHERE id=?',
                         (row['previous_status'], now, row['job_id']))
        conn.execute('UPDATE archive_repairs SET undone_at=? WHERE batch_id=?', (now, batch_id))
        conn.commit()
        return {'count': batch['batch_size']}
