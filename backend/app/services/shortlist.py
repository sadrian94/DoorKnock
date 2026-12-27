"""Read-only saved-role ranking. Fit already includes eligibility and technical fit."""
import json
from collections import Counter, defaultdict

from .cadence import event_day, visible_event
from .posting import posting_key, posting_keys, valid_destination
from .posting_facts import read_facts


def _analysis(raw):
    if not raw:
        return {}
    try:
        analysis = json.loads(raw)
        return analysis if isinstance(analysis, dict) else None
    except (TypeError, ValueError):
        return None


def _triage_issue(analysis):
    if not isinstance(analysis, dict):
        return 'invalid_analysis'
    triage = analysis.get('triage') or {}
    if not isinstance(triage, dict):
        return 'invalid_analysis'
    flags = triage.get('dealbreakers_detected') or []
    if not isinstance(flags, list):
        flags = [flags]
    if (triage.get('decision') in ('HARD_PASS', 'DO_NOT_APPLY')
            or any(str(flag).strip().casefold() not in ('', 'none', 'n/a') for flag in flags)):
        return 'dealbreaker'
    if triage.get('decision') == 'HIGH_RISK_LOW_ROI':
        return 'high_risk'
    return None


# Exact synonyms only. Never remove qualifiers, product editions or alternatives.
SKILL_NAMES = {
    'Microsoft Excel': ('Excel', 'MS Excel'),
    'Microsoft PowerPoint': ('PowerPoint', 'MS PowerPoint'),
    'Microsoft Word': ('MS Word',),
    'Microsoft Outlook': ('MS Outlook',),
    'Power BI': ('Microsoft Power BI', 'PowerBI', 'MS Power BI'),
    'Google BigQuery': ('BigQuery',),
    'User Acceptance Testing (UAT)': ('UAT', 'User Acceptance Testing'),
}
SKILL_LOOKUP = {name.casefold(): primary for primary, variants in SKILL_NAMES.items()
                for name in (primary, *variants)}


def _skill_demand(postings):
    # A requirement is evidence about a job only. Ignore candidate-facing gap narratives.
    labels = {}
    jobs = defaultdict(list)
    covered = 0
    for entries in postings.values():
        skills = {}
        for job_id, analysis in sorted(entries):
            required = analysis.get('technical_skills_required')
            if not isinstance(required, list):
                continue
            for value in required:
                if not isinstance(value, str):
                    continue
                label = ' '.join(value.split())
                key = label.casefold()
                if not label or len(label) > 80 or key in ('none', 'n/a', 'unknown', 'not specified'):
                    continue
                if key in SKILL_LOOKUP:
                    label = SKILL_LOOKUP[key]
                    key = label.casefold()
                labels.setdefault(key, label)
                skills.setdefault(key, job_id)
        covered += bool(skills)
        for key, job_id in skills.items():
            jobs[key].append(job_id)
    return {'postings': len(postings), 'covered': covered,
            'skills': [{'key': key, 'label': labels[key], 'job_ids': sorted(jobs[key]),
                        'aliases': list(SKILL_NAMES.get(labels[key], ()))}
                       for key in sorted(jobs, key=lambda k: (-len(jobs[k]), k))]}


def daily_shortlist(conn, applied_ids):
    postings = defaultdict(list)

    def include_skills(job, analysis):
        # Use the original listing where available. Unlinked imports remain distinct.
        url = next((link for link in (job['job_url'], job['application_url'])
                    if link and valid_destination(link)), None)
        identity = posting_key(url) if url else ('job', job['id'])
        postings[identity].append((job['id'], analysis or {}))

    submitted, applied_stage = set(), set()
    for row in conn.execute("""
        SELECT application_id, event_type, metadata FROM timeline_events
        WHERE event_type='application_submitted' OR to_stage='applied'
    """):
        if visible_event(row):
            target = submitted if row['event_type'] == 'application_submitted' else applied_stage
            target.add(row['application_id'])
    previous = set()
    uncertain = set()
    frequency = Counter()
    candidates = []
    for job in conn.execute("""
        SELECT j.id, j.company, j.title, j.status, j.suitability_score, j.analysis_json,
               j.job_url, j.application_url, j.location, j.salary_min, j.salary_max,
               j.created_at, j.posting_facts, j.workplace_type,
               a.id AS app_id, a.current_stage, a.applied_date, a.outcome
        FROM jobs j LEFT JOIN applications a ON a.job_id=j.id
    """):
        if (job['applied_date'] or '').strip() or job['app_id'] in submitted:
            previous.update(posting_keys(job))
            if job['id'] in applied_ids:
                include_skills(job, _analysis(job['analysis_json']))
            continue
        if job['app_id'] in applied_stage:
            uncertain.update(posting_keys(job))
        if (job['status'] not in ('saved', 'ready') or job['current_stage'] not in (None, 'saved')
                or job['outcome']):
            continue
        keys = posting_keys(job)
        frequency.update(keys)
        candidates.append((job, keys))

    ranked, review = [], []
    for job, keys in candidates:
        score = job['suitability_score']
        issues, missing = [], []
        if keys & previous:
            issues.append('previous_submission')
        elif job['app_id'] in applied_stage or keys & uncertain:
            issues.append('check_history')
        if any(frequency[key] > 1 for key in keys):
            issues.append('shared_link')
        analysis = _analysis(job['analysis_json'])
        if reason := _triage_issue(analysis):
            issues.append(reason)
        if not valid_destination(job['application_url'] or job['job_url'] or ''):
            issues.append('check_link')
        if not isinstance(score, (int, float)) or not 0 <= score <= 100:
            score = None
            issues.append('missing_fit')
        if not (job['location'] or '').strip():
            missing.append('location')
        facts = read_facts(job['posting_facts'])
        if job['salary_min'] is None and job['salary_max'] is None and 'minimum_usd' not in facts:
            missing.append('pay')
        # Prefer the listing over a potentially shared employer application form.
        if not set(issues).intersection({'previous_submission', 'check_history', 'dealbreaker', 'high_risk'}):
            include_skills(job, analysis)
        imported = event_day(job['created_at'])
        (review if issues else ranked).append({
            'job_id': job['id'], 'company': job['company'], 'title': job['title'],
            'fit': score, 'issues': issues, 'missing': missing,
            'location': job['location'], 'workplace': job['workplace_type'],
            'imported_on': imported.isoformat() if imported else None, 'facts': facts,
        })

    def alphabetical(row):
        return row['company'].casefold(), row['title'].casefold(), row['job_id']

    ranked.sort(key=lambda row: (-row['fit'], *alphabetical(row)))
    review.sort(key=alphabetical)
    return {'ranked': ranked, 'review': review, 'demand': _skill_demand(postings)}
