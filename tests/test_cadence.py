"""Observable scheduling and confirmation boundaries, using synthetic records."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import clock, crud
from app.database import get_db, init_db
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DOORKNOCK_DB_PATH", str(tmp_path / "cadence.db"))
    monkeypatch.setattr(clock, "SETTINGS_PATH", tmp_path / "time.json")
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            instant = datetime(2026, 10, 1, 15, tzinfo=timezone.utc)
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)
    monkeypatch.setattr(clock, "datetime", FrozenDatetime)
    init_db()
    with get_db() as conn:
        conn.execute("INSERT INTO jobs (id,title,company) VALUES ('job','Analyst','Example')")
        conn.execute("""INSERT INTO applications
            (id,job_id,current_stage,applied_date,next_followup_date)
            VALUES ('application','job','applied','2026-09-25','2026-09-28')""")
        conn.commit()
    return TestClient(app)


def test_submission_does_not_guess_documents(client):
    record(client, "application_submitted")
    event = client.get("/api/jobs/job").json()["timeline"][0]
    assert event["submission"]["documents"] == {}


@pytest.mark.parametrize('start,finish,kind', [
    ('interview_scheduled', 'interview_completed', 'interview'),
    ('assessment_assigned', 'assessment_submitted', 'assessment'),
])
def test_reply_preserves_confirmed_task_until_completion(client, start, finish, kind):
    record(client, start, '2026-09-28T10:00:00Z', due_date='2026-10-02')
    record(client, 'message_received', '2026-09-29T11:00:00Z')
    action = schedule(client)
    assert (action['kind'], action['due_date']) == (kind, '2026-10-02')
    record(client, start, '2026-09-30T10:00:00Z', due_date='2026-10-05')
    record(client, 'message_received', '2026-09-30T10:30:00Z')
    assert schedule(client)['due_date'] == '2026-10-05'
    record(client, finish)
    assert schedule(client)['due_date'] is None


@pytest.mark.parametrize('stage,expected', [('applied', 'status_check'), ('knocked', 'followup')])
def test_only_explicit_stage_correction_supersedes_interview(client, stage, expected):
    record(client, 'outreach_sent', '2026-09-26T10:00:00Z')
    record(client, 'interview_scheduled', '2026-09-28T10:00:00Z', due_date='2026-10-02')
    record(client, 'application_submitted', '2026-09-29T10:00:00Z')
    assert schedule(client)['kind'] == 'interview'
    record(client, 'stage_updated', to_stage=stage)
    action = schedule(client)
    assert (action['kind'], action['meaningful_date']) == (expected, '2026-10-01')


@pytest.mark.parametrize('stage,missing_date', [('knocked', None), ('recruiter_screen', '  ')])
def test_submission_with_progress_is_counted_without_moving_stage(client, stage, missing_date):
    with get_db() as conn:
        conn.execute("UPDATE applications SET current_stage='saved',applied_date=?", (missing_date,))
        conn.commit()
    if stage == 'knocked':
        record(client, 'outreach_sent', '2026-08-04T10:00:00Z', contact_scope='cold')
    else:
        record(client, 'interview_scheduled', '2026-08-15T10:00:00Z', due_date='2026-08-20')
    event = record(client, 'application_submitted', '2026-08-05T15:00:00Z', submitted_resume='external')
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == stage
    assert job['application']['applied_date'] == '2026-08-05'
    submission_event = next(e for e in job['timeline'] if e['event_type'] == 'application_submitted')
    assert submission_event['submission']['documents']['resume']['version'] == 'external'
    assert crud.get_kanban_board()['stages'][stage][0]['applied_date'] == '2026-08-05'
    dashboard = crud.get_dashboard_summary()
    assert dashboard['submitted'] == sum(w['count'] for w in dashboard['weekly_applications']) == 1
    assert dashboard['analytics']['cohorts']['all']['with_interview'] == int(stage == 'recruiter_screen')
    path = '/api/pipeline/applications/application/timeline/' + event['recorded_event_id']
    assert client.delete(path).is_success
    assert crud.get_dashboard_summary()['submitted'] == 0
    assert client.post(path + '/restore').is_success
    assert crud.get_dashboard_summary()['submitted'] == 1
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == stage


def test_historical_offer_counts_without_reopening_closed_job(client):
    record(client, 'stage_updated', to_stage='closed', outcome='withdrawn')
    record(client, 'stage_updated', '2026-09-28T16:00:00Z', to_stage='offer')
    assert schedule(client)['state'] == 'closed'
    data = crud.get_dashboard_summary()['analytics']
    assert data['records'][0]['milestones']['offer'] == '2026-09-28'
    assert data['cohorts']['all']['with_offer'] == 1


@pytest.mark.parametrize('legacy', [False, True])
def test_submission_snapshot_keeps_original_day_across_timezones(client, legacy):
    import json
    with get_db() as conn:
        conn.execute("UPDATE applications SET current_stage='saved',applied_date=NULL")
        conn.execute("UPDATE jobs SET suitability_score=95")
        conn.commit()
    clock.save_time_settings('America/Chicago')
    record(client, 'application_submitted', '2026-08-05T04:30:00Z', submitted_resume='external')
    with get_db() as conn:
        if legacy:
            meta = json.loads(conn.execute('SELECT metadata FROM timeline_events').fetchone()[0])
            meta.pop('_recorded_day')
            conn.execute('UPDATE timeline_events SET metadata=?', (json.dumps(meta),))
        conn.execute('UPDATE jobs SET suitability_score=45')
        conn.commit()
    clock.save_time_settings('America/New_York')
    data = crud.get_dashboard_summary()['analytics']
    assert data['records'][0]['applied_date'] == '2026-08-04'
    assert data['score_window']['bands']['90–100']['applications'] == 1
    job = client.get('/api/jobs/job').json()
    assert job['timeline'][0]['submission']['documents']['resume']['version'] == 'external'


def schedule(client):
    response = client.get('/api/pipeline/applications/application/cadence')
    assert response.status_code == 200
    return response.json()


def record(client, event_type, occurred_at='2026-10-01T14:00:00Z', **fields):
    if event_type == 'interview_scheduled':
        fields.setdefault('interview_stage', 'recruiter_screen')
    response = client.post('/api/pipeline/applications/application/cadence', json={
        'event_type': event_type, 'occurred_at': occurred_at, **fields})
    assert response.status_code == 200, response.text
    return response.json()


def test_cold_application_uses_ten_weekdays_and_preserves_legacy_reminder(client):
    action = schedule(client)
    assert (action['kind'], action['date']) == ('status_check', '2026-10-09')
    assert action['state'] == 'waiting'
    assert action['basis'] == 'Application submitted'
    with get_db() as conn:
        assert conn.execute("SELECT next_followup_date FROM applications").fetchone()[0] == '2026-09-28'


def test_dashboard_exposes_future_actions_without_marking_them_due(client):
    record(client, 'reminder_set', action_date='2026-12-01')
    dashboard = client.get('/api/pipeline/dashboard').json()
    assert dashboard['attention_items'] == []
    assert dashboard['scheduled_items'][0]['date'] == '2026-12-01'
    assert dashboard['scheduled_items'][0]['state'] == 'waiting'
    record(client, 'cadence_paused', occurred_at='2026-10-01T14:01:00Z')
    assert client.get('/api/pipeline/dashboard').json()['scheduled_items'] == []


def test_new_progress_returns_exact_undo_target_but_duplicate_does_not(client):
    saved = record(client, 'reminder_set', action_date='2026-10-20')
    event_id = saved['recorded_event_id']
    duplicate = record(client, 'reminder_set', action_date='2026-10-20')
    assert 'recorded_event_id' not in duplicate
    response = client.delete(f'/api/pipeline/applications/application/timeline/{event_id}')
    assert response.status_code == 200
    assert schedule(client)['date'] == '2026-10-09'
    assert event_id in [event['id'] for event in client.get('/api/jobs/job').json()['deleted_timeline']]


def test_draft_or_connection_invitation_is_not_contact_evidence(client):
    crud.transition_application_stage('application', 'knocked')
    assert schedule(client)['kind'] == 'record_review'
    record(client, 'outreach_sent', contact_scope='cold')
    action = schedule(client)
    assert (action['kind'], action['date']) == ('followup', '2026-10-12')


def test_two_unanswered_followups_pause_without_closing_then_reply_resets(client):
    record(client, 'outreach_sent', '2026-09-01T15:00:00Z', contact_scope='warm')
    record(client, 'follow_up', '2026-09-10T15:00:00Z')
    assert schedule(client)['date'] == '2026-09-21'
    record(client, 'follow_up', '2026-09-21T15:00:00Z')
    assert schedule(client)['state'] == 'paused'
    assert not client.get('/api/pipeline/dashboard').json()['attention_items']
    with get_db() as conn:
        assert conn.execute('SELECT current_stage,outcome FROM applications').fetchone()[:] == ('knocked', None)
    record(client, 'message_received', expected_response_date='2026-10-09')
    assert schedule(client)['date'] == '2026-10-13'
    assert schedule(client)['followup_count'] == 0


def test_acknowledgement_and_notes_do_not_reset_waiting_period(client):
    first = schedule(client)
    record(client, 'acknowledgement')
    with get_db() as conn:
        conn.execute("UPDATE applications SET updated_at='2026-10-01T15:00:00Z'")
        conn.commit()
    assert schedule(client)['date'] == first['date']


def test_interview_and_assessment_have_actions_even_outside_old_followup_stages(client):
    record(client, 'interview_scheduled', due_date='2026-10-02')
    action = schedule(client)
    assert action['kind'] == 'interview'
    assert action['due_date'] == '2026-10-02'
    record(client, 'interview_completed')
    assert schedule(client)['kind'] == 'thank_you'
    record(client, 'thank_you_sent')
    assert schedule(client)['date'] == '2026-10-12'
    crud.transition_application_stage('application', 'assessment')
    record(client, 'assessment_assigned', due_date='2026-10-07')
    action = schedule(client)
    assert (action['kind'], action['date'], action['due_date']) == ('assessment', '2026-10-05', '2026-10-07')
    assert client.get('/api/pipeline/dashboard').json()['attention_items'][0]['kind'] == 'assessment'


def test_pause_override_and_resume_are_independent_of_stage(client):
    record(client, 'reminder_set', action_date='2026-10-02')
    assert schedule(client)['date'] == '2026-10-02'
    record(client, 'cadence_paused')
    assert schedule(client)['state'] == 'paused'
    record(client, 'cadence_resumed', action_date='2026-10-05')
    assert schedule(client)['date'] == '2026-10-05'


@pytest.mark.parametrize('payload', [
    pytest.param({'event_type': 'interview_scheduled'}, id='missing-interview-details'),
    pytest.param({'event_type': 'follow_up', 'occurred_at': '2026-10-01T10:00:00'}, id='naive-timestamp'),
    pytest.param({'event_type': 'message_received', 'expected_response_date': 'invalid'}, id='invalid-date'),
    pytest.param({'event_type': 'cadence_resumed'}, id='resume-without-date'),
    pytest.param({'event_type': 'interview_scheduled', 'due_date': '2026-10-02'}, id='missing-round'),
    pytest.param({'event_type': 'stage_updated', 'to_stage': 'closed'}, id='missing-outcome'),
    pytest.param({'event_type': 'stage_updated', 'to_stage': 'assessment'}, id='missing-assessment-date'),
    pytest.param({'event_type': 'stage_updated', 'to_stage': 'technical_interview'}, id='missing-interview-date'),
])
def test_invalid_confirmation_preserves_stage_and_history(client, payload):
    response = client.post('/api/pipeline/applications/application/cadence', json=payload)
    assert response.status_code in (400, 422)
    with get_db() as conn:
        assert conn.execute('SELECT current_stage FROM applications').fetchone()[0] == 'applied'
        assert conn.execute('SELECT count(*) FROM timeline_events').fetchone()[0] == 0


def test_status_checks_do_not_repeat_and_unknown_dates_are_reviewed(client):
    with get_db() as conn:
        conn.execute("UPDATE applications SET applied_date='2026-08-01',updated_at='2026-10-01T15:00:00Z'")
        conn.commit()
    assert schedule(client)['kind'] == 'status_check'
    record(client, 'status_checked')
    assert schedule(client)['state'] == 'paused'
    with get_db() as conn:
        conn.execute("UPDATE applications SET applied_date='1970-01-21T11:05:03.652000',current_stage='knocked'")
        conn.commit()
    record(client, 'cadence_resumed', action_date='2026-10-05')
    assert schedule(client)['kind'] == 'record_review'


def test_same_day_reply_after_pause_reactivates_and_repeat_outreach_does_not_reset_limit(client):
    record(client, 'outreach_sent', '2026-09-01T15:00:00Z')
    record(client, 'follow_up', '2026-09-10T15:00:00Z')
    record(client, 'follow_up', '2026-09-21T15:00:00Z')
    record(client, 'outreach_sent', '2026-09-25T15:00:00Z')
    assert schedule(client)['state'] == 'paused'
    record(client, 'cadence_paused', '2026-10-01T10:00:00Z')
    record(client, 'message_received', '2026-10-01T12:00:00Z')
    assert schedule(client)['state'] == 'waiting'


def test_resume_after_limit_permits_portal_check_not_more_automatic_followups(client):
    record(client, 'outreach_sent', '2026-09-01T15:00:00Z')
    record(client, 'follow_up', '2026-09-10T15:00:00Z')
    record(client, 'follow_up', '2026-09-21T15:00:00Z')
    record(client, 'cadence_resumed', action_date='2026-10-05')
    assert (schedule(client)['kind'], schedule(client)['date']) == ('status_check', '2026-10-05')
    assert client.post('/api/pipeline/applications/application/cadence', json={'event_type':'follow_up'}).status_code == 400


def test_finished_status_check_consumes_an_old_manual_override(client):
    with get_db() as conn:
        conn.execute("UPDATE applications SET applied_date='2026-08-01'")
        conn.commit()
    record(client, 'reminder_set', '2026-09-20T15:00:00Z', action_date='2026-09-30')
    record(client, 'status_checked')
    assert schedule(client)['state'] == 'paused'


@pytest.mark.parametrize('stage', ['saved', 'offer'])
def test_inactive_schedule_does_not_mislabel_saved_or_offer_as_closed(client, stage):
    crud.transition_application_stage('application', stage)
    assert schedule(client)['label'] == 'No follow-up scheduled'


def test_retrying_same_confirmed_event_does_not_count_two_followups(client):
    record(client, 'outreach_sent', '2026-09-01T15:00:00Z')
    record(client, 'follow_up', '2026-09-10T15:00:00Z')
    record(client, 'follow_up', '2026-09-10T15:00:00Z')
    assert schedule(client)['followup_count'] == 1
    with get_db() as conn:
        assert conn.execute("SELECT count(*) FROM timeline_events WHERE event_type='follow_up'").fetchone()[0] == 1


def test_assessment_update_sets_stage_and_deadline_in_one_history_entry(client):
    record(client, 'assessment_assigned', due_date='2026-10-07')
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == 'assessment'
    assert job['status'] == 'in_progress'
    assert job['next_action']['kind'] == 'assessment'
    assert len(job['timeline']) == 1
    assert (job['timeline'][0]['from_stage'], job['timeline'][0]['to_stage']) == ('applied', 'assessment')
    record(client, 'assessment_submitted', '2026-10-01T14:30:00Z')
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == 'assessment'
    assert job['next_action']['kind'] == 'followup'


def test_selected_interview_round_is_synced_and_completion_retains_it(client):
    record(client, 'interview_scheduled', due_date='2026-10-02', interview_stage='technical_interview')
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'technical_interview'
    record(client, 'interview_completed', '2026-10-01T14:30:00Z')
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'technical_interview'
    assert schedule(client)['kind'] == 'thank_you'


def test_stage_and_event_roll_back_together_when_history_cannot_be_written(client):
    import sqlite3
    with get_db() as conn:
        conn.execute("""CREATE TRIGGER fail_history BEFORE INSERT ON timeline_events
                        BEGIN SELECT RAISE(ABORT, 'synthetic history failure'); END""")
        conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        record(client, 'assessment_assigned', due_date='2026-10-07')
    with get_db() as conn:
        assert conn.execute('SELECT current_stage FROM applications').fetchone()[0] == 'applied'
        assert conn.execute('SELECT count(*) FROM timeline_events').fetchone()[0] == 0


def test_historical_progress_does_not_regress_current_stage(client):
    record(client, 'interview_scheduled', due_date='2026-10-02', interview_stage='final_round')
    record(client, 'assessment_assigned', '2026-09-20T15:00:00Z', due_date='2026-09-25')
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'final_round'
    assert schedule(client)['kind'] == 'interview'



def test_generic_stage_update_uses_same_assessment_flow_and_confirmed_close(client):
    record(client, 'stage_updated', to_stage='assessment', due_date='2026-10-07')
    assert schedule(client)['kind'] == 'assessment'
    record(client, 'stage_updated', '2026-10-01T14:30:00Z', to_stage='closed', outcome='withdrawn')
    with get_db() as conn:
        assert conn.execute('SELECT current_stage,outcome FROM applications').fetchone()[:] == ('closed', 'withdrawn')
    assert schedule(client)['state'] == 'closed'


def test_contact_updates_do_not_regress_an_interview_or_reopen_closed_records(client):
    record(client, 'interview_scheduled', due_date='2026-10-02', interview_stage='final_round')
    record(client, 'outreach_sent', '2026-10-01T14:30:00Z')
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'final_round'
    assert client.get('/api/pipeline/applications/application/cadence').json()['kind'] == 'interview'
    crud.transition_application_stage('application', 'closed', outcome='rejected')
    response = client.post('/api/pipeline/applications/application/cadence', json={
        'event_type': 'assessment_assigned', 'due_date':'2026-10-07'})
    assert response.status_code == 400
    with get_db() as conn:
        assert conn.execute('SELECT current_stage,outcome FROM applications').fetchone()[:] == ('closed', 'rejected')


def latest_event_id(client):
    return client.get('/api/jobs/job').json()['timeline'][0]['id']


def delete_event(client, event_id, application='application'):
    return client.delete(f'/api/pipeline/applications/{application}/timeline/{event_id}')


def test_delete_wrong_progress_restores_stage_and_schedule_and_undo(client):
    baseline = schedule(client)
    record(client, 'assessment_assigned', due_date='2026-10-07')
    event_id = latest_event_id(client)
    result = delete_event(client, event_id)
    assert result.status_code == 200
    job = client.get('/api/jobs/job').json()
    assert job['timeline'] == []
    assert job['application']['current_stage'] == 'applied'
    assert schedule(client) == baseline
    with get_db() as conn:
        assert conn.execute('SELECT COUNT(*) FROM timeline_events').fetchone()[0] == 1
    restored = client.post(f'/api/pipeline/applications/application/timeline/{event_id}/restore')
    assert restored.status_code == 200
    job = client.get('/api/jobs/job').json()
    assert len(job['timeline']) == 1
    assert job['application']['current_stage'] == 'assessment'
    assert schedule(client)['kind'] == 'assessment'


def test_delete_followup_recomputes_count_and_is_idempotent(client):
    record(client, 'outreach_sent')
    record(client, 'follow_up', '2026-10-01T14:30:00Z')
    event_id = latest_event_id(client)
    assert schedule(client)['followup_count'] == 1
    assert delete_event(client, event_id).status_code == 200
    assert delete_event(client, event_id).status_code == 200
    assert schedule(client)['followup_count'] == 0
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'knocked'


def test_deleting_older_progress_and_restoring_cannot_overwrite_newer_stage(client):
    record(client, 'assessment_assigned', due_date='2026-10-07')
    older = latest_event_id(client)
    record(client, 'interview_scheduled', '2026-10-01T14:30:00Z', due_date='2026-10-08', interview_stage='final_round')
    assert delete_event(client, older).status_code == 200
    assert client.post(f'/api/pipeline/applications/application/timeline/{older}/restore').status_code == 200
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'final_round'


def test_timeline_delete_is_scoped_to_the_application(client):
    record(client, 'assessment_assigned', due_date='2026-10-07')
    event_id = latest_event_id(client)
    assert delete_event(client, event_id, 'wrong-application').status_code == 404
    assert len(client.get('/api/jobs/job').json()['timeline']) == 1


def test_undo_after_new_progress_does_not_restore_old_stage(client):
    record(client, 'assessment_assigned', due_date='2026-10-07')
    event_id = latest_event_id(client)
    assert delete_event(client, event_id).status_code == 200
    record(client, 'interview_scheduled', '2026-10-01T14:30:00Z', due_date='2026-10-08', interview_stage='final_round')
    assert client.post(f'/api/pipeline/applications/application/timeline/{event_id}/restore').status_code == 200
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'final_round'


def test_delete_stage_chain_returns_to_original_state(client):
    record(client, 'assessment_assigned', due_date='2026-10-07')
    older = latest_event_id(client)
    record(client, 'interview_scheduled', '2026-10-01T14:30:00Z', due_date='2026-10-08', interview_stage='final_round')
    newer = latest_event_id(client)
    assert delete_event(client, older).status_code == 200
    assert delete_event(client, newer).status_code == 200
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == 'applied'
    assert len(job['deleted_timeline']) == 2


def test_legacy_stage_event_deletion_preserves_stage_and_can_be_restored(client):
    crud.transition_application_stage('application', 'closed', outcome='rejected')
    event_id = latest_event_id(client)
    result = delete_event(client, event_id)
    assert result.status_code == 200
    assert 'Review the stage' in result.json()['message']
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == 'closed'
    assert job['application']['outcome'] == 'rejected'
    assert job['timeline'] == []
    assert len(job['deleted_timeline']) == 1
    assert client.post(f'/api/pipeline/applications/application/timeline/{event_id}/restore').status_code == 200
    assert len(client.get('/api/jobs/job').json()['timeline']) == 1


def test_delete_confirmed_close_restores_previous_outcome_and_status(client):
    record(client, 'stage_updated', to_stage='closed', outcome='withdrawn')
    event_id = latest_event_id(client)
    assert delete_event(client, event_id).status_code == 200
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == 'applied'
    assert job['application']['outcome'] is None
    assert client.post(f'/api/pipeline/applications/application/timeline/{event_id}/restore').status_code == 200
    job = client.get('/api/jobs/job').json()
    assert job['application']['outcome'] == 'withdrawn'
    assert job['status'] == 'archived'


def test_new_progress_after_legacy_stage_can_be_undone(client):
    crud.transition_application_stage('application', 'knocked')
    with get_db() as conn:
        conn.execute("UPDATE timeline_events SET occurred_at='2026-09-30T15:00:00Z' WHERE event_type='stage_change'")
        conn.commit()
    record(client, 'assessment_assigned', due_date='2026-10-07')
    event_id = latest_event_id(client)
    assert delete_event(client, event_id).status_code == 200
    assert client.get('/api/jobs/job').json()['application']['current_stage'] == 'knocked'


def test_thank_you_previews_status_followup_without_recording_it(client):
    record(client, 'interview_completed', interview_stage='recruiter_screen', expected_response_date='2026-10-09')
    action = schedule(client)
    assert action['kind'] == 'thank_you'
    assert action['upcoming_actions'][0]['kind'] == 'followup'
    assert action['upcoming_actions'][0]['date'] == '2026-10-13'
    with get_db() as conn:
        assert conn.execute("SELECT count(*) FROM timeline_events WHERE event_type='thank_you_sent'").fetchone()[0] == 0
    record(client, 'thank_you_sent')
    assert schedule(client)['kind'] == 'followup'
    record(client, 'cadence_paused')
    assert schedule(client)['upcoming_actions'] == []


def test_scheduled_interview_preview_waits_for_confirmed_completion(client):
    record(client, 'interview_scheduled', due_date='2026-10-06')
    action = schedule(client)
    assert action['current_stage'] == 'recruiter_screen'
    assert action['upcoming_actions'][0]['kind'] == 'thank_you'
    assert action['upcoming_actions'][0]['date'] is None
    assert action['upcoming_actions'][0]['condition']


def test_status_check_preview_uses_thirty_day_review_and_clears_when_paused(client):
    action = schedule(client)
    assert action['upcoming_actions'][0]['date'] == '2026-10-25'
    record(client, 'status_checked')
    assert schedule(client)['date'] == '2026-10-25'
    assert schedule(client)['upcoming_actions'] == []


def test_followup_preview_reflects_allowance_and_reply_resets_it(client):
    record(client, 'outreach_sent', '2026-09-01T15:00:00Z', contact_scope='warm')
    assert schedule(client)['upcoming_actions'][0]['kind'] == 'followup'
    assert schedule(client)['upcoming_actions'][0]['date'] is None
    record(client, 'follow_up', '2026-09-10T15:00:00Z')
    assert schedule(client)['upcoming_actions'][0]['kind'] == 'paused'
    record(client, 'message_received')
    assert schedule(client)['upcoming_actions'][0]['kind'] == 'followup'
    record(client, 'stage_updated', to_stage='closed', outcome='rejected')
    assert schedule(client)['upcoming_actions'] == []


def test_thank_you_preview_respects_manual_date_and_stays_out_of_attention(client):
    record(client, 'interview_completed', interview_stage='recruiter_screen')
    record(client, 'reminder_set', action_date='2026-10-20')
    action = schedule(client)
    assert action['upcoming_actions'][0]['date'] == '2026-10-20'
    items = client.get('/api/pipeline/dashboard').json()['attention_items']
    assert len(items) == 1
    assert items[0]['kind'] == 'thank_you'
    record(client, 'thank_you_sent')
    assert schedule(client)['date'] == '2026-10-20'


def test_saved_job_submission_flow_reuses_record_and_preserves_actual_date(client):
    with get_db() as conn:
        conn.execute("DELETE FROM applications WHERE id='application'")
        conn.commit()
    assert client.get('/api/jobs/job').json()['application'] is None
    started = client.post('/api/jobs/job/start-application').json()
    assert started['current_stage'] == 'saved'
    assert started['applied_date'] is None
    retried = client.post('/api/jobs/job/start-application').json()
    assert retried['id'] == started['id']
    response = client.post(f"/api/pipeline/applications/{started['id']}/cadence", json={
        'event_type': 'application_submitted', 'occurred_at': '2026-09-25T14:00:00Z',
    })
    assert response.status_code == 200
    job = client.get('/api/jobs/job').json()
    assert job['application']['current_stage'] == 'applied'
    assert job['application']['applied_date'] == '2026-09-25'
    assert job['next_action']['date'] == '2026-10-09'
    assert len(job['timeline']) == 1
    with get_db() as conn:
        assert conn.execute('SELECT count(*) FROM applications').fetchone()[0] == 1


def test_later_counts_only_saved_postponements_without_closing(client):
    record(client, 'reminder_set', '2026-10-01T10:00:00Z', action_date='2026-10-08')
    assert schedule(client)['postponement_count'] == 0
    first = record(client, 'reminder_set', '2026-10-01T11:00:00Z', action_date='2026-10-08', reminder_source='later')
    assert first['postponement_count'] == 1
    record(client, 'reminder_set', '2026-10-01T11:00:00Z', action_date='2026-10-08', reminder_source='later')
    assert schedule(client)['postponement_count'] == 1
    second = record(client, 'reminder_set', '2026-10-01T12:00:00Z', action_date='2026-10-15', reminder_source='later')
    assert second['postponement_count'] == 2
    assert second['date'] == '2026-10-15'
    with get_db() as conn:
        assert conn.execute('SELECT current_stage,outcome FROM applications').fetchone()[:] == ('applied', None)
    record(client, 'acknowledgement')
    assert schedule(client)['postponement_count'] == 2
    record(client, 'message_received')
    assert schedule(client)['postponement_count'] == 0


def test_deleted_later_is_excluded_and_restoring_recounts(client):
    record(client, 'reminder_set', action_date='2026-10-08', reminder_source='later')
    with get_db() as conn:
        event_id = conn.execute("SELECT id FROM timeline_events WHERE event_type='reminder_set'").fetchone()[0]
    url = f'/api/pipeline/applications/application/timeline/{event_id}'
    assert client.delete(url).status_code == 200
    assert schedule(client)['postponement_count'] == 0
    assert client.post(url + '/restore').status_code == 200
    assert schedule(client)['postponement_count'] == 1


@pytest.mark.parametrize('event,fields', [
    ('status_checked', {}), ('interview_scheduled', {'due_date':'2026-10-06'}),
    ('assessment_assigned', {'due_date':'2026-10-06'}),
])
def test_actual_progress_resets_later_count(client, event, fields):
    record(client, 'reminder_set', '2026-10-01T10:00:00Z', action_date='2026-10-08', reminder_source='later')
    record(client, event, **fields)
    assert schedule(client)['postponement_count'] == 0


def test_later_source_cannot_tag_an_unrelated_event(client):
    response = client.post('/api/pipeline/applications/application/cadence', json={
        'event_type':'acknowledgement', 'reminder_source':'later',
    })
    assert response.status_code == 400
    with get_db() as conn:
        assert conn.execute('SELECT count(*) FROM timeline_events').fetchone()[0] == 0


def test_pause_after_postponed_interview_stops_reminders_without_changing_stage(client):
    record(client, 'interview_scheduled', '2026-10-01T09:00:00Z', due_date='2026-10-06')
    record(client, 'reminder_set', '2026-10-01T10:00:00Z', action_date='2026-10-08', reminder_source='later')
    record(client, 'reminder_set', '2026-10-01T11:00:00Z', action_date='2026-10-15', reminder_source='later')
    record(client, 'cadence_paused')
    assert schedule(client)['state'] == 'paused'
    with get_db() as conn:
        assert conn.execute('SELECT current_stage,outcome FROM applications').fetchone()[:] == ('recruiter_screen', None)


def test_status_review_requires_thirty_days_and_two_confirmed_checks(client):
    with get_db() as conn:
        conn.execute("UPDATE applications SET applied_date='2026-09-01'")
        conn.commit()
    record(client, 'status_checked', '2026-09-16T14:00:00Z')
    assert schedule(client)['status_check_count'] == 1
    assert schedule(client)['status_review_required'] is False
    result = record(client, 'status_checked', '2026-10-01T14:00:00Z')
    assert result['status_check_count'] == 2
    assert result['days_without_progress'] == 30
    assert result['status_review_required'] is True
    assert result['state'] == 'paused'
    with get_db() as conn:
        assert conn.execute('SELECT current_stage,outcome FROM applications').fetchone()[:] == ('applied', None)
    record(client, 'message_received', '2026-10-01T14:01:00Z')
    assert schedule(client)['status_check_count'] == 0
    assert schedule(client)['status_review_required'] is False


def test_multiple_recent_checks_do_not_imply_ghosting(client):
    record(client, 'status_checked', '2026-10-01T10:00:00Z')
    record(client, 'status_checked', '2026-10-01T11:00:00Z')
    assert schedule(client)['status_check_count'] == 2
    assert schedule(client)['status_review_required'] is False


def test_status_review_respects_promised_response_and_explicit_pause(client):
    record(client, 'message_received', '2026-08-31T14:00:00Z', expected_response_date='2026-10-09')
    record(client, 'status_checked', '2026-09-16T14:00:00Z')
    record(client, 'status_checked', '2026-10-01T14:00:00Z')
    assert schedule(client)['status_review_required'] is False
    record(client, 'cadence_paused')
    assert schedule(client)['status_review_required'] is False


def test_status_review_can_resume_waiting_without_repeating_prompt_immediately(client):
    with get_db() as conn:
        conn.execute("UPDATE applications SET applied_date='2026-09-01'")
        conn.commit()
    record(client, 'status_checked', '2026-09-16T14:00:00Z')
    record(client, 'status_checked', '2026-10-01T12:00:00Z')
    assert schedule(client)['status_review_required'] is True
    resumed = record(client, 'cadence_resumed', action_date='2026-10-08')
    assert resumed['status_review_required'] is False
    assert resumed['kind'] == 'status_check'
    assert resumed['date'] == '2026-10-08'
    assert resumed['status_check_count'] == 2


def test_deleted_status_check_is_excluded_from_review(client):
    with get_db() as conn:
        conn.execute("UPDATE applications SET applied_date='2026-09-01'")
        conn.commit()
    record(client, 'status_checked', '2026-09-16T14:00:00Z')
    record(client, 'status_checked', '2026-10-01T12:00:00Z')
    with get_db() as conn:
        event_id = conn.execute("SELECT id FROM timeline_events WHERE occurred_at='2026-10-01T12:00:00+00:00'").fetchone()[0]
    url = f'/api/pipeline/applications/application/timeline/{event_id}'
    assert client.delete(url).status_code == 200
    assert schedule(client)['status_check_count'] == 1
    assert schedule(client)['status_review_required'] is False
    assert client.post(url + '/restore').status_code == 200
    assert schedule(client)['status_review_required'] is True


def test_next_actions_sort_by_date_before_action_priority(client):
    with get_db() as conn:
        conn.execute("INSERT INTO jobs (id,title,company) VALUES ('interview-job','Analyst','Example')")
        conn.execute("INSERT INTO applications (id,job_id,current_stage,applied_date) VALUES ('interview-app','interview-job','applied','2026-09-25')")
        conn.execute("INSERT INTO jobs (id,title,company) VALUES ('undated-job','Analyst','Example')")
        conn.execute("INSERT INTO applications (id,job_id,current_stage) VALUES ('undated-app','undated-job','applied')")
        conn.commit()
    record(client, 'reminder_set', action_date='2026-10-02')
    response = client.post('/api/pipeline/applications/interview-app/cadence', json={
        'event_type':'interview_scheduled', 'due_date':'2026-10-15', 'interview_stage':'recruiter_screen',
    })
    assert response.status_code == 200
    items = client.get('/api/pipeline/dashboard').json()['attention_items']
    assert [(item['application_id'], item['date']) for item in items] == [
        ('application', '2026-10-02'), ('interview-app', '2026-10-13'), ('undated-app', None),
    ]


def test_next_actions_use_action_priority_when_dates_match(client):
    with get_db() as conn:
        for job_id, application_id in [('interview-job','interview-app'), ('contact-job','contact-app')]:
            conn.execute("INSERT INTO jobs (id,title,company) VALUES (?, 'Analyst','Example')", (job_id,))
            conn.execute("INSERT INTO applications (id,job_id,current_stage,applied_date) VALUES (?,?,'applied','2026-09-25')", (application_id,job_id))
        conn.commit()
    record(client, 'reminder_set', action_date='2026-10-02')
    for application_id, payload in [
        ('interview-app', {'event_type':'interview_scheduled','due_date':'2026-10-06','interview_stage':'recruiter_screen'}),
        ('contact-app', {'event_type':'outreach_sent','occurred_at':'2026-09-25T14:00:00Z','contact_scope':'warm'}),
    ]:
        assert client.post(f'/api/pipeline/applications/{application_id}/cadence', json=payload).status_code == 200
    items = client.get('/api/pipeline/dashboard').json()['attention_items']
    assert [item['date'] for item in items] == ['2026-10-02'] * 3
    assert [item['kind'] for item in items] == ['interview', 'followup', 'status_check']
