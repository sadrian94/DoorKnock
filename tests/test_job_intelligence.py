import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import crud
from app.database import get_db, init_db
from app.main import app


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    monkeypatch.setenv('DOORKNOCK_DB_PATH', str(tmp_path / 'dashboard.db'))
    monkeypatch.setattr(crud, 'local_today', lambda: date(2026, 5, 1))
    init_db()
    client = TestClient(app)

    def read():
        response = client.get('/api/pipeline/dashboard')
        assert response.status_code == 200
        return response.json()

    return read


def job(db, key, day=None, stage='saved', score=80, link=None, analysis=None, status='saved'):
    db.execute("""INSERT INTO jobs(id,title,company,suitability_score,job_url,analysis_json,status)
                  VALUES (?, 'Role', 'Example', ?, ?, ?, ?)""",
               (key, score, link if link is not None else f'https://example.invalid/{key}', analysis, status))
    db.execute('INSERT INTO applications(id,job_id,current_stage,applied_date) VALUES (?,?,?,?)',
               (key, key, stage, day))


def event(db, key, kind, day='2026-04-01', metadata=None, stage=None):
    db.execute("""INSERT INTO timeline_events(id,application_id,event_type,occurred_at,metadata,to_stage,title)
                  VALUES (hex(randomblob(16)),?,?,?,?,?,'Sample')""",
               (key, kind, day, json.dumps(metadata), stage))


def test_first_month_excludes_recent_invalid_and_unsubmitted_contacts(dashboard):
    empty = dashboard()['analytics']['outcome_window']
    assert empty['applications'] == 0 and empty['first_date'] is None and not empty['resumes']
    with get_db() as db:
        for key, day in [('a', '2026-04-01'), ('b', '2026-03-31'), ('pending', '2026-04-02'),
                         ('missing', None), ('future', '2026-05-09'), ('bad', 'invalid')]:
            job(db, key, day, 'applied')
        job(db, 'outreach')
        event(db, 'outreach', 'message_received')
        for day in ['2026-04-01', '2026-04-30']:
            event(db, 'a', 'message_received', day)
            event(db, 'a', 'interview_completed', day)
            event(db, 'a', 'stage_updated', day, {'outcome': 'rejected'}, 'closed')
        event(db, 'b', 'acknowledgement')
        event(db, 'b', 'message_received', '2026-03-30')
        event(db, 'b', 'message_received', '2026-04-30')
        event(db, 'b', 'stage_change', stage='closed')
        event(db, 'b', 'interview_scheduled', '2026-04-30')
        event(db, 'pending', 'interview_scheduled', '2026-04-03')
        db.commit()
    result = dashboard()['analytics']['outcome_window']
    assert (result['applications'], result['pending'], result['missing_dates']) == (2, 1, 3)
    assert (result['first_date'], result['last_date']) == ('2026-03-31', '2026-04-01')
    assert [result[k] for k in ('interview', 'completed', 'reply', 'rejection')] == [1, 1, 1, 1]


def test_reversal_and_restoration_recompute_outcomes(dashboard):
    with get_db() as db:
        job(db, 'a', '2026-04-01', 'applied')
        event(db, 'a', 'message_received')
        crud._transition_application_stage(db, 'a', 'closed', 'rejected', occurred_at='2026-04-09T15:00:00Z')
        db.commit()
    for deleted, count in [(True, 0), (False, 1)]:
        with get_db() as db:
            db.execute("""UPDATE timeline_events SET metadata=json_set(coalesce(metadata,'{}'),'$._deleted_at',?)
                          WHERE event_type='stage_change'""", ('2026-04-11' if deleted else None,))
            db.execute("UPDATE timeline_events SET metadata=? WHERE event_type='message_received'",
                       (json.dumps({'_deleted_at': '2026-04-11' if deleted else None}),))
            db.commit()
        window = dashboard()['analytics']['outcome_window']
        assert window['reply'] == window['rejection'] == count


def test_only_reviewed_gmail_closures_supply_confirmed_outcomes(dashboard):
    with get_db() as db:
        for key, reviewed, outcome in [('a', True, 'rejected'), ('b', False, 'rejected'),
                                       ('c', True, 'offer_declined'), ('d', False, 'offer_accepted')]:
            job(db, key, '2026-04-01', 'closed', status='archived')
            event(db, key, 'stage_change', stage='closed', metadata={
                'source': 'gmail', 'reviewed': reviewed, 'event_code': 'rejected',
                '_stage_after': {'current_stage': 'closed', 'outcome': outcome}})
        db.commit()
    data = dashboard()['analytics']
    assert data['outcome_window']['rejection'] == 1
    assert data['cohorts']['all']['with_offer'] == 1


def test_resumes_use_visible_same_day_snapshots_and_full_identity(dashboard):
    def record(key, version, digest='', day='2026-04-01', deleted=False):
        resume = dict(version=version, sha256=digest, filename='private.pdf')
        event(db, key, 'application_submitted', day, {
            '_submission': {'documents': {'resume': resume}}, '_deleted_at': '2026-04-02' if deleted else None})

    with get_db() as db:
        for key in 'abcdefghi':
            job(db, key, '2026-04-01', 'applied')
        record('a', 'v001', 'a' * 64)
        record('a', 'none', deleted=True)
        record('b', 'v002', 'a' * 64)
        record('c', 'v001', 'a' * 63 + 'b')
        record('d', 'none')
        record('e', 'external')
        record('f', 'v001', 'invalid')
        record('g', 'none', day='2026-04-02')
        record('h', 'external')
        record('h', 'none')
        event(db, 'b', 'interview_scheduled')
        db.commit()
    groups = dashboard()['analytics']['outcome_window']['resumes']
    assert 'private.pdf' not in json.dumps(groups)
    by_jobs = {''.join(sorted(j['job_id'] for j in g['jobs'])): g for g in groups}
    assert {k: g['kind'] for k, g in by_jobs.items()} == {
        'ab': 'published', 'c': 'published', 'd': 'none', 'e': 'external', 'fghi': 'unknown'}
    assert by_jobs['ab']['interviews'] == 1
    assert by_jobs['ab']['fingerprint'] != by_jobs['c']['fingerprint']


def test_shortlist_order_review_reasons_and_no_private_payload(dashboard):
    with get_db() as db:
        for key in ['z', 'a', 'best', 'reversed']:
            job(db, key, score=90 if key == 'best' else 80)
        event(db, 'reversed', 'application_submitted', metadata={'_deleted_at': '2026-04-03'})
        job(db, 'submitted', '2026-04-01', link='https://example.invalid/role?id=1')
        job(db, 'duplicate', link='https://example.invalid/role?id=1&utm_source=test')
        job(db, 'other', link='https://example.invalid/role?id=2', score=0)
        for key in ['left', 'right']:
            job(db, key, link='https://example.invalid/shared')
        job(db, 'event')
        event(db, 'event', 'application_submitted')
        job(db, 'legacy')
        event(db, 'legacy', 'stage_change', stage='applied')
        job(db, 'archived', status='archived')
        job(db, 'closed', stage='closed')
        job(db, 'none', score=None, link='')
        job(db, 'pass', score=99, analysis='{"triage":{"decision":"HARD_PASS"}}')
        job(db, 'flag', analysis='{"triage":{"dealbreakers_detected":["private flag"]}}')
        job(db, 'broken', analysis='{')
        db.commit()
    data = dashboard()['shortlist']
    assert dashboard()['shortlist'] == data
    assert [r['job_id'] for r in data['ranked']] == ['best', 'a', 'reversed', 'z', 'other']
    assert data['ranked'][0]['missing'] == ['location', 'pay']
    assert {r['job_id']: r['issues'] for r in data['review']} == {
        'duplicate': ['previous_submission'], 'left': ['shared_link'], 'right': ['shared_link'],
        'none': ['check_link', 'missing_fit'], 'pass': ['dealbreaker'], 'flag': ['dealbreaker'],
        'broken': ['invalid_analysis'], 'legacy': ['check_history']}
    assert 'private flag' not in json.dumps(data) and 'example.invalid' not in json.dumps(data)


def test_distinct_skill_demand_counts_postings_and_keeps_gap_notes_private(dashboard):
    with get_db() as db:
        for key, url, skills in [
            ('a', '1', ['SQL', 'sql', 'C++', 'None', None]),
            ('b', '1&utm_medium=test', ['SQL', 'C++']),
            ('c', '2', [' SQL ', 'C#']),
            ('d', '3', 'SQL'),
            ('e', '4', ['SQL']),
        ]:
            analysis = {'technical_skills_required': skills, 'gaps_and_mitigation': [{'gap': 'private gap'}]}
            if key == 'e':
                analysis['triage'] = {'decision': 'HARD_PASS'}
            job(db, key, link='https://example.invalid/open?id=' + url, analysis=json.dumps(analysis))
        job(db, 'sent', day='2026-04-01', analysis='{"technical_skills_required":["SQL"]}')
        db.commit()
    demand = dashboard()['shortlist']['demand']
    assert (demand['covered'], demand['postings']) == (3, 4)
    assert {s['key']: s['job_ids'] for s in demand['skills']} == {
        'sql': ['a', 'c', 'sent'], 'c++': ['a'], 'c#': ['c']}
    assert 'private gap' not in json.dumps(demand)


def test_skill_names_group_exact_aliases_once_per_listing(dashboard):
    with get_db() as db:
        for key, skills in [
            ('a', ['Excel', 'MS Excel', 'PowerBI', 'Advanced Excel', 'UAT']),
            ('b', ['Microsoft Excel', 'Microsoft Power BI', 'Power BI or Tableau', 'User Acceptance Testing']),
        ]:
            job(db, key, analysis=json.dumps({'technical_skills_required': skills}))
        db.commit()
    skills = {row['label']: row for row in dashboard()['shortlist']['demand']['skills']}
    for label in ('Microsoft Excel', 'Power BI', 'User Acceptance Testing (UAT)'):
        assert skills[label]['job_ids'] == ['a', 'b']
    assert 'Excel' in skills['Microsoft Excel']['aliases']
    assert skills['Advanced Excel']['job_ids'] == ['a']
    assert skills['Power BI or Tableau']['job_ids'] == ['b']


def test_skills_survive_submission_and_closure_without_relisting(dashboard):
    analysis = json.dumps({'technical_skills_required': ['SQL']})
    with get_db() as db:
        job(db, 'closed', stage='closed', status='archived', day='2026-01-01', analysis=analysis)
        job(db, 'applied', stage='applied', status='applied', analysis=analysis, link='')
        event(db, 'applied', 'application_submitted')
        job(db, 'copy', analysis=analysis, link='https://example.invalid/closed?utm_medium=other')
        job(db, 'unknown', stage='closed', status='archived', analysis=analysis)
        db.commit()
    data = dashboard()['shortlist']
    assert not data['ranked']
    assert [r['job_id'] for r in data['review']] == ['copy']
    assert data['demand']['postings'] == 2
    assert data['demand']['skills'][0]['job_ids'] == ['applied', 'closed']


def test_posting_facts_are_opt_in_local_and_conflict_checked(dashboard):
    origin = 'http://127.0.0.1:8000'
    client = TestClient(app, base_url=origin, client=('127.0.0.1', 5000))
    headers = {'Origin': origin, 'X-DoorKnock-Action': 'posting-facts'}
    source = {'title': 'Test', 'company': 'Example', 'job_description': 'Role',
              'salary_min': 1, 'job_url': 'https://example.invalid/open'}
    result = client.post('/api/jobs/import', json=source).json()
    path = '/api/jobs/' + result['job']['id'] + '/posting-facts'
    role = dashboard()['shortlist']['review'][0]
    assert role['imported_on'] and role['facts'] == {}
    facts = {'published_on': '2020-05-01', 'verified_open_on': '2020-05-11',
             'industry': 'Example', 'minimum_usd': 25, 'period': 'hour'}
    payload = {'facts': facts, 'previous': {}}
    assert client.put(path, json=payload).status_code == 403
    for bad in [{'published_on': '2999-12-31'}, {'published_on': '2020-02-30'},
                {'published_on': '2020-05-12', 'verified_open_on': '2020-05-01'},
                {'minimum_usd': 20}, {'period': 'year'}, {'stage': 'applied'},
                {'minimum_usd': 25.125, 'period': 'hour'}]:
        assert client.put(path, headers=headers, json={**payload, 'facts': bad}).status_code == 422
    assert client.put(path, headers=headers, json=payload).is_success
    assert client.put(path, headers=headers, json={**payload, 'facts': {}}).status_code == 409
    client.post('/api/jobs/import', json={**source, 'posting_facts': {'industry': 'Other'}})
    assert dashboard()['shortlist']['review'][0]['facts'] == facts
    with get_db() as db:
        assert db.execute('SELECT current_stage FROM applications').fetchone()[0] == 'saved'
        assert db.execute('SELECT count(*) FROM timeline_events').fetchone()[0] == 0
    assert client.put(path, headers=headers, json={'previous': facts, 'facts': {}}).is_success
    assert dashboard()['shortlist']['review'][0]['facts'] == {}
    source.update(job_url='https://example.invalid/another', posting_facts=facts)
    assert client.post('/api/jobs/import', json=source).is_success
    assert any(r['facts'] == facts for r in dashboard()['shortlist']['review'])
    with get_db() as db:
        db.execute("UPDATE jobs SET posting_facts='invalid' WHERE id=?", (result['job']['id'],))
        db.commit()
    assert client.put(path, headers=headers, json=payload).status_code == 409
    with get_db() as db:
        assert db.execute('SELECT posting_facts FROM jobs WHERE id=?', (result['job']['id'],)).fetchone()[0] == 'invalid'


def test_verified_date_survives_a_time_zone_change(monkeypatch):
    from app.services.posting_facts import PostingInput, read_facts

    monkeypatch.setattr('app.services.posting_facts.local_today', lambda: date(2026, 5, 1))
    stored = PostingInput(verified_open_on='2026-05-01', industry='Example').stored()
    monkeypatch.setattr('app.services.posting_facts.local_today', lambda: date(2026, 4, 30))
    assert read_facts(stored) == {'verified_open_on': '2026-05-01', 'industry': 'Example'}
    with pytest.raises(ValueError):
        PostingInput(verified_open_on='2026-05-01')
