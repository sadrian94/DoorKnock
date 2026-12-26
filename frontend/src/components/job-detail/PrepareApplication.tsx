import { useEffect, useState } from 'react';
import { Check, CircleAlert, CircleCheck, Copy, FileText, Play, RefreshCw, Terminal } from 'lucide-react';
import type { Job } from '../../types';
import { applicationCommand, documentKinds, documentRef, type Selections } from '../../lib/applicationCommand';
import { useDocumentOptions } from '../../lib/useDocumentOptions';
import { isReadiness, readinessItems, type Readiness } from '../../lib/applicationReadiness';
import { SubmissionSummary } from '../SubmissionFields';
import { formatDateTime } from '../../lib/time';
import { useTimeSettings } from '../../timeSettings';

const selectStyle = 'mt-2 block w-full rounded-lg border border-ui-line-strong bg-ui-page p-2 text-sm text-ui-body';

type Props = { job: Job; onTimeline: () => void };

function RelatedSubmission({ id, number }: { id: string; number: number }) {
  const { settings } = useTimeSettings();
  const [open, setOpen] = useState(false);
  const [match, setMatch] = useState<Job | null>();
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch('/api/jobs/' + encodeURIComponent(id), { signal: controller.signal });
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (!controller.signal.aborted) setMatch(data?.id === id ? data : null);
      } catch {
        if (!controller.signal.aborted) setMatch(null);
      }
    }
    void load();
    return () => controller.abort();
  }, [id, open]);
  const events = match?.timeline?.filter(event => event.event_type === 'application_submitted') || [];
  return <details className="mt-2" onToggle={e => setOpen(e.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">Review match {number}</summary>
    {match ? <div className="mt-2 break-words rounded-lg bg-ui-panel p-3">
      <h4 className="font-semibold">{match.title} · {match.company}</h4>
      <p className="text-xs text-ui-muted">{[match.location, match.source_job_id || match.id].filter(Boolean).join(' · ')}</p>
      {events.map(event => <div key={event.id} className="mt-2 text-xs">
        Submitted {formatDateTime(event.occurred_at, settings.timezone)}
        <SubmissionSummary event={event} />
      </div>)}
      {!events.length && <p className="mt-2 text-xs">{match.application?.applied_date ?
        'Applied ' + match.application.applied_date : 'Submission no longer visible. Recheck this job.'}</p>}
    </div> : <p role="status">{match === null ? 'Could not load this record. Close and reopen to retry.' : 'Checking the related application…'}</p>}
  </details>;
}

export function PrepareApplication(props: Props) {
  const [revision, setRevision] = useState(0);
  return <Preparation key={props.job.id + ':' + revision} {...props} refresh={() => setRevision(v => v + 1)} />;
}

function Preparation({ job, onTimeline, refresh }: Props & { refresh: () => void }) {
  const { options, failed } = useDocumentOptions(job.id);
  const [review, setReview] = useState<Readiness | null>();
  const [launch, setLaunch] = useState({ busy: false, message: '', started: false });
  const endpoint = '/api/jobs/' + encodeURIComponent(job.id);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch(endpoint + '/readiness', { signal: controller.signal, cache: 'no-store' });
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (!controller.signal.aborted) setReview(isReadiness(data) ? data : null);
      } catch {
        if (!controller.signal.aborted) setReview(null);
      }
    }
    void load();
    return () => controller.abort();
  }, [endpoint]);
  const [selected, setSelected] = useState<Selections>({ resume: '', cover_letter: '' });
  const [channel, setChannel] = useState('chrome');
  const [usJob, setUsJob] = useState(false);
  const [copy, setCopy] = useState<{ command: string; ok: boolean } | null>(null);
  const command = applicationCommand(job.id, channel, selected, options, usJob);
  const copied = copy?.command === command && copy?.ok;
  const desktop = review?.desktop && window.self === window.top;
  const stage = job.application?.current_stage || job.application_stage;
  const previous = review?.submitted ?? (job.application?.applied_date || job.timeline?.some(e => e.event_type === 'application_submitted'));
  const count = Object.values(selected).filter(Boolean).length;

  async function startAssistant() {
    if (!command || !desktop || !review?.profile || launch.busy) return;
    setLaunch({ busy: true, started: false, message: 'Starting local assistant…' });
    try {
      const response = await fetch(endpoint + '/assistant', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-DoorKnock-Action': 'prepare' },
        body: JSON.stringify({ channel, us_job: usJob, resume: selected.resume || null, cover_letter: selected.cover_letter || null }),
      });
      const result = await response.json();
      if (response.status === 202 && result.status === 'started') {
        setLaunch({ busy: false, started: true, message: 'Check the new terminal window. Verify the employer and link before typing OPEN.' });
      } else {
        setLaunch({ busy: false, started: false, message: typeof result.detail === 'string' ? result.detail : 'Unable to start. Recheck the job or copy the command.' });
      }
    } catch {
      setLaunch({ busy: false, started: false, message: 'No response. Check for an open assistant window before retrying.' });
    }
  }

  async function copyCommand() {
    if (!command) return;
    try {
      await navigator.clipboard.writeText(command);
      setCopy({ command, ok: true });
    } catch {
      setCopy({ command, ok: false });
    }
  }

  return <section className="mx-auto max-w-3xl space-y-4 text-sm text-ui-body" aria-label="Prepare application">
    <div className="flex items-center justify-between gap-2">
      <h3 className="text-lg font-semibold text-ui-heading">Prepare application</h3>
      <button type="button" disabled={launch.busy} onClick={refresh} title="Recheck and clear selections"
        className="flex items-center gap-1 text-xs text-ui-muted hover:text-ui-heading"><RefreshCw size={13} /> Reset &amp; recheck</button>
    </div>
    {review ? <ul className="grid gap-3 rounded-xl border border-ui-line-soft p-4 sm:grid-cols-2">
      {readinessItems(review, usJob, options, failed).map(item => <li key={item.title} className="flex items-start gap-2">
        {item.good ? <CircleCheck className="mt-0.5 shrink-0 text-ui-ink-emerald-400" size={16} /> :
          <CircleAlert className="mt-0.5 shrink-0 text-ui-ink-amber-400" size={16} />}
        <div className="min-w-0"><strong className="font-semibold">{item.title}</strong>
          <p className="break-words text-xs leading-relaxed text-ui-muted">{item.text}</p></div>
      </li>)}
    </ul> : <p role="status" className="text-xs text-ui-muted">{review === null ?
      'Local checks unavailable. Verify the destination, profile and submission history manually.' : 'Checking local records…'}</p>}
    {!!review?.related_job_ids.length && <div className="rounded-lg border border-ui-line-amber-500/50 bg-ui-fill-amber-500/10 p-3">
      Another submission shares a link with this job. Compare requisitions before applying.
      {review.related_job_ids.map((id, i) => <RelatedSubmission key={id} id={id} number={i + 1} />)}
    </div>}
    {(previous || (stage && stage !== 'saved')) && <p className="rounded-lg border border-ui-line-amber-500/50 bg-ui-fill-amber-500/10 p-3">
      {previous ? 'A submission is already recorded.' : 'This job has progressed beyond Saved.'}
      {' '}<button type="button" onClick={onTimeline} className="font-semibold underline">Check the timeline</button> before applying again.
    </p>}
    <fieldset disabled={launch.busy || launch.started} className="rounded-xl border border-ui-line-soft p-4">
      <legend className="flex items-center gap-2 px-1 font-semibold text-ui-heading"><FileText size={16} /> Optional attachments</legend>
      <p className="text-xs text-ui-muted">Choose the exact published PDFs to preview. Leave both blank to review the form without files.</p>
      {!options ? <p role="status" className="mt-3">{failed ? 'Could not verify the files. Only a session without attachments is available.' : 'Checking published files…'}</p> :
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {documentKinds.map(([kind, label]) => <label key={kind} className="min-w-0 font-medium">{label}
            <select className={selectStyle} value={selected[kind]} disabled={!options[kind].length}
              onChange={e => { setCopy(null); setSelected({ ...selected, [kind]: e.target.value }); }}>
              <option value="">{options[kind].length ? 'No attachment' : 'No verified versions'}</option>
              {options[kind].map(doc => <option key={doc.version} value={documentRef(doc)}>{doc.version} · {doc.filename}</option>)}
            </select>
          </label>)}
        </div>}
    </fieldset>
    <div className="space-y-3 rounded-xl border border-ui-line-soft bg-ui-page/60 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="flex items-center gap-2 font-semibold text-ui-heading"><Terminal size={16} /> Local browser session</h4>
        <select aria-label="Browser" value={channel} disabled={launch.busy || launch.started} onChange={e => { setCopy(null); setChannel(e.target.value); }}
          className="rounded-lg border border-ui-line-strong bg-ui-page p-2 text-xs">
          <option value="chrome">Chrome</option><option value="msedge">Microsoft Edge</option>
        </select>
      </div>
      <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-ui-line-soft bg-ui-panel p-3">
        <input type="checkbox" className="mt-0.5" disabled={launch.busy || launch.started} checked={usJob}
          onChange={e => { setCopy(null); setUsJob(e.target.checked); }} />
        <span className="font-medium">This job is in the United States
          <span className="mt-1 block text-xs font-normal text-ui-muted">Include confirmed US-only answers in the local preview. Leave unchecked if unsure.</span>
        </span>
      </label>
      <p className="text-xs text-ui-muted">{desktop ? 'Start opens a local Windows terminal for your review.' :
        'Run the command in a terminal from the DoorKnock project folder.'} No website opens until you confirm the destination.</p>
      {command ? <>
        <details open={copy?.command === command && !copy.ok}>
          <summary className="cursor-pointer text-xs text-ui-muted">Show terminal command</summary>
          <code className="mt-2 block select-all break-all rounded-lg border border-ui-line-soft bg-ui-panel p-3 text-xs leading-relaxed">{command}</code>
        </details>
      </> : <p role="alert">Could not build a command. Check the job ID and document versions.</p>}
    </div>
    <p className="text-xs leading-relaxed text-ui-muted">Review fields before typing FILL. The site may autosave. The assistant never submits or changes the timeline. Record a confirmed submission separately in Update progress.</p>
    {command && <div className="sticky -bottom-4 -mx-4 border-t border-ui-line bg-ui-panel px-4 py-3 sm:-bottom-6 sm:-mx-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span aria-live="polite" className="text-xs text-ui-muted">{count ? `${count} PDF${count === 1 ? '' : 's'} selected for review` : 'No files selected'}</span>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={copyCommand} className="flex items-center gap-2 rounded-lg border border-ui-line-strong px-2 py-2 text-xs font-semibold">
            {copied ? <Check size={15} /> : <Copy size={15} />}{copied ? 'Copied' : 'Copy command'}
          </button>
          {desktop && <button type="button" disabled={!review?.profile || launch.busy || launch.started}
            onClick={startAssistant} className="flex items-center gap-2 rounded-lg bg-ui-fill-amber-600 px-3 py-2 text-xs font-bold text-ui-on-action disabled:opacity-50">
            <Play size={14} /> {launch.started ? 'Started' : 'Start assistant'}
          </button>}
        </div>
      </div>
      {launch.message && <p role="status" className="mt-2 text-xs font-medium">{launch.message}</p>}
      {copy?.command === command && !copy.ok && <p role="alert">Clipboard unavailable. Select and copy the command above.</p>}
    </div>}
  </section>;
}
