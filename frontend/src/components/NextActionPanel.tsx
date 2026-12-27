import { useEffect, useState } from 'react';
import type { NextAction } from '../types';
import { SubmissionFields } from './SubmissionFields';
import { InterviewPrep } from './InterviewPrep';
import { defaultProgressEvent } from '../lib/progressDefaults';
import { defaultReminderDate, formatDate } from '../lib/time';
import { useTimeSettings } from '../timeSettings';

const EVENTS = [
  ['application_submitted', 'Application submitted'], ['outreach_sent', 'Contacted'],
  ['follow_up', 'Follow-up sent'], ['message_received', 'Substantive reply received'],
  ['acknowledgement', 'Acknowledgement received'], ['interview_scheduled', 'Interview scheduled'],
  ['interview_completed', 'Interview completed'], ['thank_you_sent', 'Thank-you sent'],
  ['assessment_assigned', 'Assessment assigned'], ['assessment_submitted', 'Assessment submitted'],
  ['status_checked', 'Status checked'], ['reminder_set', 'Set reminder date'],
  ['cadence_paused', 'Pause reminders'], ['cadence_resumed', 'Resume reminders'], ['stage_updated', 'Change stage / close application'],
];

function localInputNow() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

const ROUNDS = [['recruiter_screen', 'Recruiter screen'], ['team_match', 'Team interview'], ['technical_interview', 'Technical interview'], ['final_round', 'Final round']];
const STAGES = [['saved','Saved'], ['applied','Applied'], ['knocked','Contacted'], ['assessment','Assessment'], ...ROUNDS, ['offer','Offer'], ['closed','Closed']];

const DIRECT_ACTIONS = ['followup', 'status_check', 'thank_you', 'assessment', 'interview_review'];

export type RecordedProgress = { applicationId: string; eventId?: string; eventType: string };

export function NextActionPanel({ action, currentStage, onRecorded, onSaved, onBusyChange, onReviewChange, onDirtyChange, compact = false, advance = false, disabled = false }: { action: NextAction; currentStage: string; onRecorded: (progress?: RecordedProgress) => void | Promise<void>; onSaved?: (progress: RecordedProgress) => void; onBusyChange?: (busy: boolean) => void; onReviewChange?: (review: boolean) => void; onDirtyChange?: (dirty: boolean) => void; compact?: boolean; advance?: boolean; disabled?: boolean }) {
  const { settings } = useTimeSettings();
  const [open, setOpen] = useState(false);
  const [edited, setEdited] = useState(false);
  const [reviewState, setReviewState] = useState<{ action: NextAction; value: NextAction } | null>(null);
  const reviewAction = reviewState?.action === action ? reviewState.value : null;
  const shownAction = reviewAction || action;
  const suggestedEvent = defaultProgressEvent(currentStage, shownAction.kind);
  const shortcut = (currentStage === 'saved' || (DIRECT_ACTIONS.includes(shownAction.kind) && !['closed', 'offer'].includes(currentStage)))
    ? EVENTS.find(([eventType]) => eventType === suggestedEvent) : undefined;
  const [event, setEvent] = useState(suggestedEvent);
  const [quick, setQuick] = useState(false);
  const [fromLater, setFromLater] = useState(false);
  const [dismissed, setDismissed] = useState<{ appId: string; count: number; checks: number }>({
    appId: action.application_id, count: 0, checks: 0,
  });
  const dismissedCount = dismissed.appId === action.application_id ? dismissed.count : 0;
  const dismissedChecks = dismissed.appId === action.application_id ? dismissed.checks : 0;
  const [occurred, setOccurred] = useState(localInputNow);
  const [deadline, setDeadline] = useState('');
  const [startTime, setStartTime] = useState('');
  const [cancelId, setCancelId] = useState('');
  const [expected, setExpected] = useState('');
  const [scope, setScope] = useState('cold');
  const [round, setRound] = useState(ROUNDS.some(([key]) => key === currentStage) ? currentStage : '');
  const [stage, setStage] = useState(currentStage);
  const [outcome, setOutcome] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [pendingProgress, setPendingProgress] = useState<RecordedProgress>();
  const needsDeadline = ['interview_scheduled', 'assessment_assigned', 'reminder_set', 'cadence_resumed'].includes(event) || (event === 'stage_updated' && (stage === 'assessment' || ROUNDS.some(([key]) => key === stage)));
  const hasExpected = ['message_received', 'interview_completed', 'assessment_submitted'].includes(event);
  const scheduling = event === 'interview_scheduled' || (event === 'stage_updated' && ROUNDS.some(([key]) => key === stage));
  const browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const displayDate = (value: string) => formatDate(value, settings.timezone, { month: 'short', day: 'numeric', year: 'numeric' });
  const postponements = shownAction.postponement_count || 0;
  const needsPostponementReview = postponements >= 2 && postponements > dismissedCount
    && !['closed', 'paused'].includes(shownAction.state);
  const statusChecks = shownAction.status_check_count || 0;
  const needsStatusReview = !!shownAction.status_review_required && statusChecks > dismissedChecks;
  const needsReview = needsPostponementReview || needsStatusReview;

  useEffect(() => { onBusyChange?.(busy); return () => onBusyChange?.(false); }, [busy, onBusyChange]);
  useEffect(() => { onReviewChange?.(!!reviewAction); return () => onReviewChange?.(false); }, [reviewAction, onReviewChange]);
  useEffect(() => { onDirtyChange?.(open && edited); return () => onDirtyChange?.(false); }, [open, edited, onDirtyChange]);

  function start(eventType: string, isQuick: boolean) {
    setEvent(eventType); setQuick(isQuick); setEdited(false); setOpen(true);
    setFromLater(eventType === 'reminder_set' && isQuick);
    setOccurred(localInputNow());
    setDeadline(eventType === 'reminder_set' ? defaultReminderDate(settings.timezone) : '');
    setStartTime('');
    setCancelId('');
    setExpected(''); setError('');
    setRound(ROUNDS.some(([key]) => key === currentStage) ? currentStage : '');
    setStage(currentStage); setOutcome('');
  }

  const isSubmission = event === 'application_submitted' || (event === 'stage_updated' && stage === 'applied');

  async function record(form: HTMLFormElement) {
    setBusy(true);
    setError('');
    try {
      const payload: Record<string, string> = { event_type: event, occurred_at: new Date(occurred).toISOString() };
      if (event === 'interview_scheduled' || event === 'interview_completed') payload.interview_stage = round;
      if (scheduling && startTime) {
        payload.interview_time = startTime;
        payload.interview_timezone = settings.timezone;
      }
      if (event === 'interview_cancelled') payload.cancelled_interview_id = cancelId;
      if (event === 'stage_updated') { payload.to_stage = stage; if (stage === 'closed') payload.outcome = outcome; }
      if (needsDeadline) payload[['reminder_set', 'cadence_resumed'].includes(event) ? 'action_date' : 'due_date'] = deadline;
      if (event === 'reminder_set' && fromLater) payload.reminder_source = 'later';
      if (hasExpected && expected) payload.expected_response_date = expected;
      if (event === 'outreach_sent') payload.contact_scope = scope;
      if (event === 'application_submitted' && expected) payload.review_after = expected;
      if (isSubmission) {
        const data = new FormData(form);
        for (const key of ['submitted_resume', 'submitted_cover_letter']) {
          const value = data.get(key);
          if (typeof value === 'string' && value) payload[key] = value;
        }
      }
      let applicationId = action.application_id;
      if (!applicationId) {
        const started = await fetch(`/api/jobs/${encodeURIComponent(action.job_id)}/start-application`, { method: 'POST' });
        const application = await started.json();
        if (!started.ok || !application.id) throw new Error(typeof application.detail === 'string' ? application.detail : 'Could not create the application record.');
        applicationId = application.id;
      }
      const response = await fetch(`/api/pipeline/applications/${encodeURIComponent(applicationId)}/cadence`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Check the event and dates.');
      const progress = { applicationId, eventId: result.recorded_event_id, eventType: event };
      setPendingProgress(progress);
      setEdited(false);
      onSaved?.(progress);
      if ((event === 'reminder_set' && fromLater && result.postponement_count >= 2
           && !['closed', 'paused'].includes(result.state))
          || (event === 'status_checked' && result.status_review_required)) {
        // Keep the row mounted until the user reviews it, even if its new date
        // falls outside the Dashboard's attention window.
        setReviewState({ action, value: result });
        setOpen(false);
        return;
      }
      await onRecorded(progress);
      setDismissed({
        appId: action.application_id,
        count: (result.postponement_count || 0) < 2 ? 0 : dismissedCount,
        checks: (result.status_check_count || 0) < 2 ? 0 : dismissedChecks,
      });
      setReviewState(null);
      setOpen(false);
      setExpected('');
      setDeadline('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not record the event.');
    } finally { setBusy(false); }
  }

  async function keepWaiting() {
    setBusy(true); setError('');
    try {
      await onRecorded(pendingProgress);
      setDismissed({ appId: action.application_id, count: postponements, checks: statusChecks });
      setReviewState(null);
    } catch {
      setError('The reminder is saved. Refresh the application to reload its actions.');
    } finally { setBusy(false); }
  }

  return (
    <section className={compact ? "py-3" : "mx-6 my-3 rounded-xl border border-ui-line bg-ui-panel p-4"} aria-label="Next action">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {!compact && <div>
          <p className="text-sm font-semibold text-ui-ink-amber-300">{shownAction.label}
            {shownAction.date && <span className="ml-2 text-ui-body">{displayDate(shownAction.date)}</span>}
            {shownAction.state === 'waiting' && !shownAction.interview && <span className="ml-2 text-xs text-ui-subtle">Waiting for response</span>}
          </p>
          {action.due_date && <p className="mt-1 text-xs text-ui-body">{action.interview ? 'Interview' : 'Deadline'} · {displayDate(action.due_date)}</p>}
          <p className="mt-1 text-xs text-ui-muted">{shownAction.reason}</p>
          <details className="mt-1 text-[0.6875rem] text-ui-subtle"><summary className="cursor-pointer">Why this date?</summary><p>Based on: {shownAction.basis || 'Current stage'} · {shownAction.followup_count}/2 status follow-ups · Later used {postponements} {postponements === 1 ? 'time' : 'times'} since last progress · {statusChecks} status checks since last substantive progress · dates use weekdays (Mon–Fri)</p></details>
        </div>}
        <div className="flex flex-wrap gap-2">
        {shortcut && <button disabled={busy || disabled} onClick={() => start(shortcut[0], true)} className="rounded-lg bg-ui-fill-amber-600 px-3 py-2 text-xs font-semibold text-ui-on-action">{shortcut[1]}</button>}
        {shownAction.state !== 'closed' && <button disabled={busy || disabled} onClick={() => start(shownAction.state === 'paused' ? 'cadence_resumed' : 'reminder_set', true)} className="rounded-lg border border-ui-line-strong px-3 py-2 text-xs text-ui-secondary">{shownAction.state === 'paused' ? 'Resume' : 'Later'}</button>}
        {advance && !['paused', 'closed'].includes(shownAction.state) && <button disabled={busy || disabled} onClick={() => start('cadence_paused', true)} className="rounded-lg border border-ui-line-strong px-3 py-2 text-xs text-ui-secondary">Pause tracking</button>}
        <button disabled={busy || disabled} onClick={() => open ? setOpen(false) : start(suggestedEvent, false)} className="rounded-lg border border-ui-line-strong px-3 py-2 text-xs text-ui-secondary hover:bg-ui-raised">
          {open ? 'Cancel' : 'Update progress'}
        </button>
        </div>
      </div>
      {needsReview && !open && <div role="status" className="mt-3 rounded-lg border border-ui-line-amber-800/60 bg-ui-fill-amber-950/20 p-3">
        <p className="text-sm text-ui-ink-amber-200">{needsStatusReview
          ? `You have checked the status ${statusChecks} times with no substantive progress for ${shownAction.days_without_progress} days. Keep tracking it?`
          : `You have postponed this application ${postponements} times. Keep tracking it?`}</p>
        <p className="mt-1 text-xs text-ui-muted">{needsStatusReview
          ? 'The employer may not respond. This is a possibility, not a confirmed rejection or ghosting outcome.'
          : `${shownAction.date ? `Reminder saved for ${displayDate(shownAction.date)}. ` : ''}Postponing does not establish an employer outcome.`}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button disabled={busy || disabled} onClick={() => start('cadence_paused', true)} className="rounded border border-ui-line-strong px-3 py-2 text-xs text-ui-secondary">Pause tracking</button>
          <button disabled={busy || disabled} onClick={() => {
            if (needsStatusReview && shownAction.state === 'paused') {
              start('cadence_resumed', true); setDeadline(defaultReminderDate(settings.timezone));
            } else { void keepWaiting(); }
          }} className="rounded border border-ui-line-strong px-3 py-2 text-xs text-ui-secondary">Keep waiting</button>
          <button disabled={busy || disabled} onClick={() => { start('stage_updated', true); setStage('closed'); }} className="rounded border border-ui-line-strong px-3 py-2 text-xs text-ui-secondary">Close application</button>
        </div>
      </div>}
      {!open && !reviewAction && action.interview && <InterviewPrep key={action.interview.event_id} action={action} />}
      {!open && error && <p role="alert" className="mt-2 text-xs text-ui-ink-red-300">{error}</p>}
      {!compact && !!action.upcoming_actions?.length && <div className="mt-3 border-t border-ui-line pt-3">
        <p className="text-xs font-semibold text-ui-body">Coming next · tentative</p>
        <ul className="mt-2 space-y-2">{action.upcoming_actions.map((planned, index) => <li key={index} className="text-xs text-ui-muted">
          <span className="text-ui-body">{planned.label} · {planned.date ? displayDate(planned.date) : 'Date pending confirmation'}</span>
          <p className="mt-1">{planned.condition}</p>
        </li>)}</ul>
      </div>}
      {open && <form onChange={() => setEdited(true)} onSubmit={(e) => { e.preventDefault(); if (!busy && !disabled) void record(e.currentTarget); }} className="mt-4 space-y-3 border-t border-ui-line pt-4">
        <fieldset disabled={busy || disabled} className="space-y-3">
        <p className="text-xs text-ui-muted">{quick ? 'Confirm what actually happened and its date before saving.' : 'Choose what happened. Saving updates your stage, timeline and next action together.'}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-xs text-ui-body">What happened?
            <select required value={event} onChange={(e) => {
              setEvent(e.target.value); setFromLater(false); setStartTime(''); setExpected('');
              setCancelId(action.interview?.event_id || '');
              setDeadline(e.target.value === 'reminder_set' ? defaultReminderDate(settings.timezone) : '');
            }} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2">
              <option value="">Choose what happened</option>
              {action.interview && <option value="interview_cancelled">Interview cancelled</option>}
              <optgroup label="Progress">{EVENTS.filter(([value]) => !['reminder_set', 'cadence_paused', 'cadence_resumed', 'acknowledgement', 'stage_updated'].includes(value)).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</optgroup>
              <optgroup label="More options">{EVENTS.filter(([value]) => ['reminder_set', 'cadence_paused', 'cadence_resumed', 'acknowledgement', 'stage_updated'].includes(value)).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</optgroup>
            </select>
          </label>
          {(event === 'interview_scheduled' || event === 'interview_completed') && <label className="text-xs text-ui-body">Interview round
            <select required value={round} onChange={(e) => setRound(e.target.value)} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2"><option value="">Choose round</option>{ROUNDS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
          </label>}
          {event === 'stage_updated' && <label className="text-xs text-ui-body">Confirmed stage
            <select value={stage} onChange={(e) => { setStage(e.target.value); setStartTime(''); }} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2">{STAGES.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
          </label>}
          {event === 'stage_updated' && stage === 'closed' && <label className="text-xs text-ui-body">Confirmed outcome
            <select required value={outcome} onChange={(e) => setOutcome(e.target.value)} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2"><option value="">Choose outcome</option>{['rejected', 'withdrawn', 'offer_accepted', 'offer_declined', 'ghosted'].map((key) => <option key={key} value={key}>{key.replaceAll('_', ' ')}</option>)}</select>
          </label>}
          {needsDeadline && <label className="text-xs text-ui-body">{['reminder_set', 'cadence_resumed'].includes(event) ? 'Next action date' : (event === 'interview_scheduled' || (event === 'stage_updated' && stage !== 'assessment')) ? 'Confirmed interview date' : 'Confirmed assessment deadline'}
            <input required type="date" value={deadline} onChange={(e) => { setDeadline(e.target.value); setStartTime(''); }} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2" />
          </label>}
          {scheduling && <label className="text-xs text-ui-body">Confirmed start time (optional) · {settings.timezone}
            <input type="time" value={startTime} onChange={e => setStartTime(e.target.value)} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2" />
          </label>}
          {event === 'interview_cancelled' && <p className="text-xs text-ui-body">Record only a confirmed cancellation. For a new date, choose Interview scheduled instead.</p>}
          {(hasExpected || event === 'application_submitted') && <label className="text-xs text-ui-body">{event === 'application_submitted' ? 'Posting closes / review starts after (optional)' : 'Employer response date (optional)'}
            <input type="date" value={expected} onChange={(e) => setExpected(e.target.value)} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2" />
          </label>}
          {event === 'outreach_sent' && <label className="text-xs text-ui-body">Contact context
            <select value={scope} onChange={(e) => setScope(e.target.value)} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2">
              <option value="cold">First outreach · 7 weekdays</option><option value="warm">Recruiter or referral contact · 5 weekdays</option>
            </select>
          </label>}
        </div>
        {isSubmission && <SubmissionFields key={action.job_id} jobId={action.job_id} />}
        <details open={quick} className="text-xs text-ui-muted"><summary className="cursor-pointer">Event date (defaults to now)</summary>          <label className="text-xs text-ui-body">Event time ({browserZone})
            <input required type="datetime-local" value={occurred} onChange={(e) => setOccurred(e.target.value)} className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2" />
          </label>
        </details>
        {error && <p role="alert" className="text-xs text-ui-ink-red-300">{error}</p>}
        <button disabled={busy || disabled} className="rounded-lg bg-ui-fill-amber-600 px-3 py-2 text-xs font-semibold text-ui-on-action disabled:opacity-50">{busy ? 'Saving…' : advance ? 'Save & next' : 'Save progress'}</button>
        </fieldset>
      </form>}
    </section>
  );
}
