import { useState } from 'react';
import { Check, Copy, FileText, Terminal } from 'lucide-react';
import type { Job } from '../../types';
import { applicationCommand, documentKinds, documentRef, type Selections } from '../../lib/applicationCommand';
import { useDocumentOptions } from '../../lib/useDocumentOptions';

const selectStyle = 'mt-2 block w-full rounded-lg border border-ui-line-strong bg-ui-page p-2 text-sm text-ui-body';

function destinationHost(job: Job) {
  try {
    const url = new URL(job.application_url || job.job_url || '');
    if (url.protocol === 'https:' && !url.username && !url.password) return url.host;
  } catch { /* The terminal can request the destination instead. */ }
  return null;
}

export function PrepareApplication({ job, onTimeline }: { job: Job; onTimeline: () => void }) {
  const { options, failed } = useDocumentOptions(job.id);
  const [selected, setSelected] = useState<Selections>({ resume: '', cover_letter: '' });
  const [channel, setChannel] = useState('chrome');
  const [usJob, setUsJob] = useState(false);
  const [copy, setCopy] = useState<{ command: string; ok: boolean } | null>(null);
  const command = applicationCommand(job.id, channel, selected, options, usJob);
  const copied = copy?.command === command && copy?.ok;
  const destination = destinationHost(job);
  const stage = job.application?.current_stage || job.application_stage;
  const previous = job.application?.applied_date || job.timeline?.some(e => e.event_type === 'application_submitted');
  const count = Object.values(selected).filter(Boolean).length;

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
    <div>
      <h3 className="text-lg font-semibold text-ui-heading">Prepare application</h3>
      <p className="mt-1 break-words text-ui-muted">{destination
        ? <>Review the saved link to <strong className="text-ui-body">{destination}</strong> in the terminal before opening it.</>
        : 'Have the official HTTPS application link ready to paste in the terminal.'}</p>
    </div>
    {(previous || (stage && stage !== 'saved')) && <p className="rounded-lg border border-ui-line-amber-500/50 bg-ui-fill-amber-500/10 p-3">
      {previous ? 'A submission is already recorded.' : 'This job has progressed beyond Saved.'}
      {' '}<button type="button" onClick={onTimeline} className="font-semibold underline">Check the timeline</button> before applying again.
    </p>}
    <fieldset className="rounded-xl border border-ui-line-soft p-4">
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
        <select aria-label="Browser" value={channel} onChange={e => { setCopy(null); setChannel(e.target.value); }}
          className="rounded-lg border border-ui-line-strong bg-ui-page p-2 text-xs">
          <option value="chrome">Chrome</option><option value="msedge">Microsoft Edge</option>
        </select>
      </div>
      <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-ui-line-soft bg-ui-panel p-3">
        <input type="checkbox" className="mt-0.5" checked={usJob}
          onChange={e => { setCopy(null); setUsJob(e.target.checked); }} />
        <span className="font-medium">This job is in the United States
          <span className="mt-1 block text-xs font-normal text-ui-muted">Include confirmed US-only answers in the local preview. Leave unchecked if unsure.</span>
        </span>
      </label>
      <p className="text-xs text-ui-muted">Run from the DoorKnock project folder. {destination ? 'Confirm the employer and job before typing OPEN.' : 'Enter the verified link when prompted.'}</p>
      {command ? <>
        <code className="block select-all break-all rounded-lg border border-ui-line-soft bg-ui-panel p-3 text-xs leading-relaxed">{command}</code>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span aria-live="polite" className="text-xs text-ui-muted">{count ? `${count} PDF${count === 1 ? '' : 's'} selected for review` : 'No files selected'}</span>
          <button type="button" onClick={copyCommand} className="flex items-center gap-2 rounded-lg bg-ui-fill-amber-600 px-4 py-2 text-xs font-bold text-ui-on-action">
            {copied ? <Check size={15} /> : <Copy size={15} />}{copied ? 'Copied' : 'Copy command'}
          </button>
        </div>
        {copy?.command === command && !copy.ok && <p role="alert">Clipboard unavailable. Select and copy the command above.</p>}
      </> : <p role="alert">Could not build a command. Check the job ID and document versions.</p>}
    </div>
    <p className="text-xs leading-relaxed text-ui-muted">Review fields before typing FILL. The site may autosave. The assistant never submits or changes the timeline. Record a confirmed submission separately in Update progress.</p>
  </section>;
}
