"""Read-only application cohorts for Dashboard, not a current-stage funnel."""

import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median

from .cadence import event_day, recorded_day, visible_event, _metadata

INTERVIEW_STAGES = {'recruiter_screen', 'team_match', 'technical_interview', 'final_round'}
OFFER_OUTCOMES = {'offer_accepted', 'offer_declined'}


def _milestones(event):
    kind, stage = event['event_type'], event['to_stage']
    if kind == 'message_received':
        yield 'reply'
    elif kind in ('interview_scheduled', 'interview_completed'):
        yield 'interview'
        if kind == 'interview_completed':
            yield 'completed'
    elif kind in ('stage_change', 'stage_updated'):
        metadata = _metadata(dict(event))
        # Historical changes preserve today's stage and store their target in metadata.
        if stage is None and kind == 'stage_updated' and isinstance(metadata.get('to_stage'), str):
            stage = metadata['to_stage']
        if stage in INTERVIEW_STAGES:
            yield 'interview'
        elif stage == 'offer':
            yield 'offer'
        elif stage == 'closed':
            outcome = metadata.get('outcome')
            if metadata.get('source') == 'gmail':
                if metadata.get('reviewed') is not True:
                    return
                after = metadata.get('_stage_after')
                if outcome is None and isinstance(after, dict) and after.get('current_stage') == 'closed':
                    outcome = after.get('outcome')
            if isinstance(outcome, str) and outcome in OFFER_OUTCOMES:
                yield 'offer'
            elif outcome == 'rejected':
                yield 'rejection'


def _resume(snapshot):
    docs = snapshot.get('documents')
    resume = docs.get('resume') if isinstance(docs, dict) else None
    if not isinstance(resume, dict):
        return None
    version, digest = resume.get('version'), resume.get('sha256')
    if version in ('external', 'none'):
        return version, None
    if (isinstance(version, str) and re.fullmatch(r'v\d{3,}', version)
            and isinstance(digest, str) and re.fullmatch(r'[0-9a-fA-F]{64}', digest)):
        return digest.lower(), version
    return 'unknown', None


def _resume_groups(groups):
    # Keep full digests internal. Even files with a common prefix stay separate.
    prefixes = Counter(key[:12] for key in groups)
    seen = Counter()
    for key, group in sorted(groups.items(), key=lambda pair: (-len(pair[1]['jobs']), pair[0])):
        published = len(key) == 64
        label = key[:12]
        if prefixes[label] > 1:
            seen[label] += 1
            label = f'{label}-{seen[label]}'
        yield {**group, 'kind': 'published' if published else key,
               'fingerprint': label if published else None}


def _score_breakdown(rows, today, *, first_month):
    bands = {key: {'applications': 0, 'interviews': 0} for key in ('90–100', '75–89', 'Below 75', 'Unknown')}
    pending = fallback = 0
    for day, interview, score, current in rows:
        if first_month and (today - day).days < 30:
            pending += 1
            continue
        band = ('Unknown' if not isinstance(score, (int, float)) or not 0 <= score <= 100
                else '90–100' if score >= 90 else '75–89' if score >= 75 else 'Below 75')
        fallback += int(current and band != 'Unknown')
        bands[band]['applications'] += 1
        if interview and (not first_month or (interview - day).days < 30):
            bands[band]['interviews'] += 1
    return {'bands': bands, 'pending': pending, 'current_score_fallback': fallback}


def application_analytics(conn, applications, today: date) -> dict:
    """Group by recorded application day; count later recorded outcomes per application."""
    scores = {}
    selections = defaultdict(set)
    submission_events = set()
    resume_groups = defaultdict(lambda: {'jobs': [], 'interviews': 0})
    counts = dict(interview=0, completed=0, reply=0, rejection=0)
    eligible = []
    reviews = []
    score_rows = []
    pending = 0
    milestones = defaultdict(lambda: defaultdict(set))
    events = conn.execute('''
        SELECT application_id, event_type, to_stage, occurred_at, metadata
        FROM timeline_events
        WHERE event_type IN ('interview_scheduled', 'interview_completed', 'application_submitted',
                             'message_received', 'stage_updated')
           OR to_stage = 'applied'
           OR (event_type = 'stage_change' AND
               to_stage IN ('recruiter_screen', 'team_match', 'technical_interview',
                            'final_round', 'offer', 'closed'))
        ORDER BY julianday(occurred_at), rowid
    ''')
    for event in events:
        if not visible_event(event):
            continue
        event_date = recorded_day(event)
        if event_date and event_date <= today:
            if event['event_type'] == 'application_submitted' or event['to_stage'] == 'applied':
                submission_events.add(event['application_id'])
                snapshot = _metadata(dict(event)).get('_submission')
                if isinstance(snapshot, dict) and (choice := _resume(snapshot)):
                    selections[event['application_id'], event_date].add(choice)
                if isinstance(snapshot, dict) and isinstance(snapshot.get('posting_at_recording'), dict):
                    scores.setdefault((event['application_id'], event_date),
                                      snapshot['posting_at_recording'].get('suitability_score'))
            for milestone in _milestones(event):
                milestones[event['application_id']][milestone].add(event_date)

    submitted = []
    records = []
    missing_dates = 0
    legacy_progress = 0
    for app in applications:
        history = milestones.get(app['id'], {})
        applied_day = event_day(app['applied_date'])
        stage, outcome = app['current_stage'], app['outcome']
        issues = []
        if stage == 'closed' and not outcome:
            issues.append('Closing outcome missing')
        if (stage == 'closed') != (app['status'] == 'archived'):
            issues.append('Stage and archive status disagree')
        if issues:
            reviews.append({'job_id': app['job_id'], 'company': app['company'], 'title': app['title'], 'issues': issues})
        if not applied_day or applied_day > today:
            if (app['applied_date'] or stage in INTERVIEW_STAGES | {'applied', 'offer'}
                    or outcome in OFFER_OUTCOMES or app['id'] in submission_events
                    or history.keys() & {'interview', 'offer'}):
                missing_dates += 1
            continue
        first = {
            key: min((day for day in dates if day >= applied_day), default=None)
            for key, dates in history.items()
        }
        if ((stage in INTERVIEW_STAGES and not first.get('interview')) or
                ((stage == 'offer' or outcome in OFFER_OUTCOMES) and not first.get('offer'))):
            legacy_progress += 1
        key = (app['id'], applied_day)
        score_rows.append((applied_day, first.get('interview'), scores.get(key, app['suitability_score']),
                           key not in scores))
        # Weekly resume comparisons still use complete windows, counting days 0 through 29.
        if (today - applied_day).days < 30:
            pending += 1
        else:
            eligible.append(applied_day)
            reached = {name for name in counts if first.get(name) and (first[name] - applied_day).days < 30}
            for name in reached:
                counts[name] += 1
            interviewed = 'interview' in reached
            choices = selections.get(key, set())
            files = {identity for identity, _ in choices}
            group = resume_groups[next(iter(files)) if len(files) == 1 else 'unknown']
            group['interviews'] += int(interviewed)
            group['jobs'].append({'job_id': app['job_id'], 'interview': interviewed,
                                  'version': next(iter(choices))[1] if len(choices) == 1 else None})
        submitted.append((applied_day, first))
        records.append({
            'job_id': app['job_id'], 'company': app['company'], 'title': app['title'],
            'applied_date': applied_day.isoformat(),
            'milestones': {key: day.isoformat() for key, day in first.items() if day is not None},
        })

    cohorts = {}
    score_by_range = {}
    for key, days in (('30d', 30), ('90d', 90), ('all', None)):
        start = today - timedelta(days=days - 1) if days else None
        cohort = [(day, first) for day, first in submitted if start is None or day >= start]
        rows = [row for row in score_rows if start is None or row[0] >= start]
        score_by_range[key] = {
            'to_date': _score_breakdown(rows, today, first_month=False),
            'first_month': _score_breakdown(rows, today, first_month=True),
        }
        times = [(first['interview'] - day).days for day, first in cohort if first.get('interview')]
        cohorts[key] = {
            'start_date': start.isoformat() if start else None,
            'applications': len(cohort),
            'with_interview': len(times),
            'with_completed_interview': sum(first.get('completed') is not None for _, first in cohort),
            'with_offer': sum(first.get('offer') is not None for _, first in cohort),
            'with_rejection': sum(first.get('rejection') is not None for _, first in cohort),
            'median_days_to_interview': median(times) if times else None,
        }
    return {
        'through_date': today.isoformat(),
        'outcome_window': {
            'applications': len(eligible), **counts,
            'first_date': min(eligible).isoformat() if eligible else None,
            'last_date': max(eligible).isoformat() if eligible else None,
            'pending': pending, 'missing_dates': missing_dates,
            'resumes': list(_resume_groups(resume_groups)),
        },
        'score_by_range': score_by_range,
        'score_window': score_by_range['all']['first_month'],
        'record_reviews': reviews,
        'cohorts': cohorts,
        'records': sorted(records, key=lambda row: (row['applied_date'], row['job_id']), reverse=True),
        'records_without_valid_applied_date': missing_dates,
        'dated_records_with_unverified_milestones': legacy_progress,
    }
