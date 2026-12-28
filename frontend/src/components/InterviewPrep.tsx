import { useEffect, useId, useState } from 'react';
import { BookOpen, ChevronDown, Copy, RotateCw } from 'lucide-react';
import type { NextAction } from '../types';
import { formatDate } from '../lib/time';

type Topic = {
  key: string; label: string; mentioned: boolean; on_resume: boolean | null;
  example: { text: string; scope: string; confirmed: boolean } | null;
};
type Brief = {
  application_id: string; job_id: string; title: string; company: string; stage: string; timezone: string;
  interview: NonNullable<NextAction['interview']>;
  resume: { status: 'verified' | 'unknown' | 'external' | 'none' | 'unavailable'; version?: string };
  topics: Topic[]; evidence: 'ready' | 'missing' | 'unavailable' | 'legacy';
  progress: { status: 'ready' | 'empty' | 'unavailable'; updated_at?: string;
    strengths?: string[]; practice_needs?: string[]; next_topics?: string[] };
};

const control = 'inline-flex items-center justify-center gap-2 rounded-lg border border-ui-line-strong px-3 py-2 text-xs font-semibold text-ui-body hover:bg-ui-raised disabled:opacity-50';
const heading = 'text-sm font-semibold text-ui-heading';
const resumeLabels = {
  unknown: 'Submitted version unknown',
  external: 'External resume recorded. Contents unavailable.',
  none: 'No resume submitted',
  verified: 'Submitted resume verified',
  unavailable: 'Recorded version missing or changed. Confirm the original PDF.',
};

function Practice({ brief }: { brief: Brief }) {
  const [mock, setMock] = useState(false);
  const [notice, setNotice] = useState('');
  const [topic, setTopic] = useState(0);
  const subject = brief.topics[topic];
  const command = 'Use doorknock-interview for DoorKnock job ' + brief.job_id + '. ' +
    'Read the local brief with backend.app.services.interview.prepare for application ' + brief.application_id +
    ' and event ' + brief.interview.event_id + '. If the event or topic is no longer current, stop and ask me to refresh. ' +
    (mock ? 'Run a five-question mock, one question per turn. Give feedback only at the end on answers I actually give. Exclude skipped questions from practice history and feedback.'
      : 'Ask one interview question, wait for my answer, then coach me on relevance, evidence and clarity.' +
        (subject ? ' Focus on the topic with key ' + subject.key + '.' : '')) +
    ' Keep my answers in chat. Do not change my application or contact anyone.';
  const safe = [brief.job_id, brief.application_id, brief.interview.event_id].every(id => /^[A-Za-z0-9_-]{1,100}$/.test(id));
  const progress = brief.progress;
  return <div className="space-y-3 border-t border-ui-line-soft pt-3">
    <h5 className={heading}>Practice &amp; feedback</h5>
    {progress.status === 'ready' && <div className="space-y-1 rounded-lg bg-ui-panel p-3">
      <p className="font-semibold text-ui-body">Last practice · {formatDate(progress.updated_at!, brief.timezone, { month: 'short', day: 'numeric', year: 'numeric' })}</p>
      {!!progress.strengths?.length && <p>Strengths · {progress.strengths.join(' · ')}</p>}
      {!!progress.practice_needs?.length && <p>Work on · {progress.practice_needs.join(' · ')}</p>}
      {!!progress.next_topics?.length && <p>Next · {progress.next_topics.join(' · ')}</p>}
    </div>}
    {progress.status === 'unavailable' && <p>Could not verify this job’s practice summary. It was left untouched.</p>}
    <div role="group" aria-label="Practice mode" className="flex flex-wrap gap-2">
      {[false, true].map(value => <button type="button" key={String(value)} aria-pressed={mock === value}
        onClick={() => { setMock(value); setNotice(''); }}
        className={control + ' aria-pressed:border-ui-line-amber-500 aria-pressed:text-ui-ink-amber-400'}>
        {value ? 'Five-question mock' : 'One question'}
      </button>)}
    </div>
    {mock ? <p>Motivation, relevant experience, a behavioral example, a scenario and closing. Feedback comes after the last answer.</p> : <>
      {subject && <label className="block">Practice topic
        <select className="mt-1 block w-full min-w-0 rounded-lg border border-ui-line bg-ui-panel p-2 text-sm text-ui-body"
          value={topic} onChange={e => { setTopic(Number(e.target.value)); setNotice(''); }}>
          {brief.topics.map((item, i) => <option key={item.label} value={i}>{item.label}</option>)}
        </select>
      </label>}
      <p className="font-semibold text-ui-body">Suggested practice prompt</p>
      <p className="border-l-2 border-ui-line-amber-500 pl-3 text-sm text-ui-heading">
        {subject?.example?.confirmed ? 'How does your example relate to ' + subject.label + ', and what did you personally do?'
          : subject ? 'How would you approach a task involving ' + subject.label + ' for this role?'
          : 'What interests you about this role, and which experience best explains why?'}
      </p>
      <p>Answer in chat for feedback on relevance, evidence and clarity. These are practice prompts, not employer questions.</p>
    </>}
    {safe ? <>
      <p>Paste the request into DoorKnock chat on this computer. It includes local record IDs and practice instructions. Nothing is sent automatically.</p>
      <button type="button" className={control} onClick={async () => {
        try { await navigator.clipboard.writeText(command); setNotice('Copied. Paste into DoorKnock chat.'); }
        catch { setNotice('Select and copy the request below.'); }
      }}><Copy size={14} />Copy practice request</button>
      <span role="status" className="block">{notice}</span>
      <details><summary className="cursor-pointer">View request</summary>
        <p className="mt-1 select-all text-ui-body">{command}</p>
      </details>
    </> : <p>Open DoorKnock chat and select this role by company and title to practice.</p>}
  </div>;
}

export function InterviewPrep({ action }: { action: NextAction }) {
  const [open, setOpen] = useState(false);
  const [retry, setRetry] = useState(0);
  const [brief, setBrief] = useState<Brief | null>(null);
  const [error, setError] = useState('');
  const id = useId();
  const eventId = action.interview?.event_id;
  useEffect(() => {
    if (!open || !eventId) return;
    const controller = new AbortController();
    const base = '/api/pipeline/applications/' + encodeURIComponent(action.application_id);
    async function load() {
      try {
        const response = await fetch(base + '/interview-prep/' + encodeURIComponent(eventId!), {
          method: 'POST', headers: { 'X-DoorKnock-Action': 'interview-prep' }, signal: controller.signal, cache: 'no-store',
        });
        if (response.status === 409) throw new Error('Interview changed. Refresh the original record.');
        if (!response.ok) throw new Error('Could not load the preparation brief.');
        const data: Brief = await response.json();
        if (data.application_id !== action.application_id || data.job_id !== action.job_id || data.interview.event_id !== eventId) throw new Error('Refresh the original record.');
        if (!controller.signal.aborted) setBrief(data);
      } catch (err) {
        if (!controller.signal.aborted) setError((err as Error).message);
      }
    }
    void load();
    return () => controller.abort();
  }, [action.application_id, action.job_id, eventId, open, retry]);
  if (!eventId) return null;
  const time = brief?.interview.starts_at;
  return <section className="mt-3 min-w-0 space-y-3 text-xs leading-5 text-ui-muted [overflow-wrap:anywhere]">
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" className={control + ' text-ui-ink-amber-400'} aria-expanded={open} aria-controls={id}
        onClick={() => { setBrief(null); setError(''); setOpen(!open); }}>
        <BookOpen size={15} />Interview prep<ChevronDown size={14} className={open ? 'rotate-180' : ''} />
      </button>
      {open && <button type="button" className={control} onClick={() => { setBrief(null); setError(''); setRetry(retry + 1); }}>
        <RotateCw size={13} />Refresh prep</button>}
    </div>
    {open && <div id={id} className="min-w-0 space-y-4 rounded-xl border border-ui-line-soft bg-ui-page p-3 sm:p-4">
      {error ? <p role="alert">{error}</p> : !brief ? <p role="status">Loading interview details…</p> : <>
        <header>
          <h4 className="text-base font-semibold text-ui-heading">{brief.title} · {brief.company}</h4>
          <p className="mt-1 font-medium capitalize text-ui-ink-amber-400">{(brief.interview.stage || 'Round unknown').replaceAll('_', ' ')}</p>
          <p className="text-sm text-ui-body">{formatDate(brief.interview.date, brief.timezone, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })}
            {' · '}{time ? new Date(time).toLocaleTimeString('en-US', { timeZone: brief.timezone, hour: 'numeric', minute: '2-digit' }) : 'Time unconfirmed'} · {brief.timezone}</p>
          <p>Scheduled on {brief.interview.recorded_on} · Application stage · {brief.stage.replaceAll('_', ' ')}</p>
          <p>Read only · Practice does not change your timeline or contact the employer.</p>
        </header>
        <div className="space-y-2">
          <h5 className={heading}>Role &amp; evidence</h5>
          <p>{resumeLabels[brief.resume.status]} {brief.resume.version}</p>
          {brief.evidence === 'legacy' ? <p>Legacy evidence · Examples without a confirmation status are omitted.</p>
            : brief.evidence !== 'ready' && <p>Evidence bank {brief.evidence}. Confirm your own examples before practice.</p>}
          {!brief.topics.length && <p>No matching topics available. Review the original job description and choose one example.</p>}
          {!!brief.topics.length && <p>Keyword matches are starting points. Check the original wording and limits of each example.</p>}
          {brief.topics.map(row => <details key={row.label} className="rounded-lg border border-ui-line-soft bg-ui-panel p-3">
            <summary className="cursor-pointer font-semibold text-ui-body">{row.label} · {row.example?.confirmed ? 'Confirmed example' : row.example ? 'Verify example' : 'Example needed'}</summary>
            <p className="mt-2">{row.mentioned ? 'Mentioned in the posting' : 'Analysis only · check the posting'}
              {row.on_resume != null && (row.on_resume ? ' · Found in submitted resume' : ' · No resume keyword match')}</p>
            {row.example ? <p className="mt-1 text-ui-body">{row.example.scope.replaceAll('_', ' ')} · {row.example.text}</p>
              : <p>Choose a real example or explain how you would approach the task.</p>}
          </details>)}
        </div>
        <Practice brief={brief} />
      </>}
    </div>}
  </section>;
}
