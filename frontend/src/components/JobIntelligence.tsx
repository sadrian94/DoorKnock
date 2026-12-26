import { ArrowUpRight } from 'lucide-react';
import { useState } from 'react';
import type { ApplicationAnalyticsRecord, DashboardSummary, OutcomeWindow, ShortlistRole } from '../types';
import { outcomeRate, roleGuidance } from '../lib/jobIntelligence';
import { ageDays, prioritize } from '../lib/priorities';
import { loadPreferences, PostingEditor, PreferenceEditor, SkillReview } from './ShortlistControls';

const panel = 'dashboard-surface min-w-0 rounded-2xl border border-ui-line-soft bg-ui-panel/70 p-4 sm:p-5';
const disclosure = 'cursor-pointer py-3 text-sm font-medium text-ui-body hover:text-ui-heading';
type OpenJob = { onSelectJob: (id: string) => void };

export function DailyShortlist({ data: { ranked, review, demand }, onSelectJob, today, refresh }: OpenJob & {
  data: NonNullable<DashboardSummary['shortlist']>;
  today: string; refresh: () => void;
}) {
  const [prefs, setPrefs] = useState(loadPreferences);
  const [compare, setCompare] = useState(false);
  const [editing, setEditing] = useState<{ role: ShortlistRole; trigger: HTMLButtonElement } | null>(null);
  const personalized = prefs.enabled && !compare;
  const ordered = prioritize(ranked, { ...prefs, enabled: personalized }, today);
  function roleCard(role: ShortlistRole, priority?: typeof ordered[number]) {
    const { reasons, action } = roleGuidance(role);
    const facts = role.facts;
    const age = ageDays(facts?.published_on, today);
    const showScore = personalized && priority && priority.score !== null;
    return (
      <article key={role.job_id} className="flex min-w-0 flex-col rounded-xl border border-ui-line-soft text-xs text-ui-muted">
      <button onClick={() => onSelectJob(role.job_id)}
        className="flex min-w-0 flex-1 flex-col items-start rounded-xl p-3 text-left hover:bg-ui-raised">
        <span className="flex w-full items-start justify-between gap-2">
          <span className="min-w-0 break-words">{role.company}</span>
          {role.fit !== null && <span className="shrink-0 font-semibold tabular-nums text-ui-body">Fit {Number(role.fit.toFixed(1))}/100</span>}
        </span>
        <span className="mt-1 w-full break-words text-sm font-semibold text-ui-heading">{role.title}</span>
        <span className="mt-1 w-full break-words">{[role.location, role.workplace, facts?.industry].filter(Boolean).join(' · ')}</span>
        <span className="mt-2 text-ui-body">{age === null ? 'Publication date unknown' : age === 0 ? 'Published today' : age > 30 ? 'Published ' + facts?.published_on : 'Published ' + age + (age === 1 ? ' day ago' : ' days ago')}</span>
        <span className="mt-1 leading-5">Imported {role.imported_on ?? '—'} · {facts?.verified_open_on ? 'Verified open ' + facts.verified_open_on : 'Open status unverified'}</span>
        {facts?.minimum_usd && <span className="mt-1">Listed minimum ${facts.minimum_usd}/{facts.period}</span>}
        {showScore && <span className="mt-2 font-semibold text-ui-ink-amber-400">Priority {priority.score!.toFixed(1)} · Fit rank #{priority.index + 1}</span>}
        {showScore && priority.notes.length > 0 && <span className="mt-1 leading-5">{priority.notes.join(' · ')}</span>}
        {reasons.length > 0 && <span className="mt-2 leading-5">{reasons.join(' · ')}</span>}
        <span className="mt-auto flex items-center gap-1 pt-3 font-medium text-ui-ink-amber-400">{action}
          <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5 shrink-0" />
        </span>
      </button>
      {facts && <button className="border-t border-ui-line-soft px-3 py-2.5 text-left hover:text-ui-heading"
        onClick={e => setEditing({ role, trigger: e.currentTarget })}>Edit posting details</button>}
      </article>
    );
  }
  const grid = 'grid gap-3 sm:grid-cols-2 lg:grid-cols-3';
  return (
    <section className={'order-1 ' + panel} aria-labelledby="shortlist-title">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="shortlist-title" className="font-semibold text-ui-heading">Today’s shortlist</h3>
        <PreferenceEditor prefs={prefs} onChange={value => { setPrefs(value); setCompare(false); }} />
      </div>
      <div className="mb-3 mt-1 flex flex-wrap items-center justify-between gap-2 text-xs leading-5 text-ui-muted">
        <p>{personalized ? 'Personalized priority out of 100. Unknown factors are skipped.' : 'Ranked by saved fit score.'} Older listings may still be open.</p>
        {prefs.enabled && <button className="text-ui-ink-amber-400" onClick={() => setCompare(!compare)}>{compare ? 'Show personalized order' : 'Compare fit order'}</button>}
      </div>
      {ordered.length > 0 ? <div className={grid}>{ordered.slice(0, 3).map(item => roleCard(item.role, item))}</div>
        : <p className="text-sm text-ui-body">{review.length ? 'Review the flagged roles before prioritizing them.' : 'No unsubmitted saved roles to rank.'}</p>}
      {ranked.length > 3 && <details className="mt-3 border-t border-ui-line-soft">
        <summary className={disclosure}>More ranked roles ({ranked.length - 3})</summary>
        <div className={grid}>{ordered.slice(3).map(item => roleCard(item.role, item))}</div>
      </details>}
      {review.length > 0 && <details className="mt-3 border-t border-ui-line-soft">
        <summary className={disclosure}>Needs review ({review.length})</summary>
        <div className={grid}>{review.map(role => roleCard(role))}</div>
      </details>}
      {demand && <SkillReview demand={demand} roles={[...ranked, ...review]} onSelectJob={onSelectJob} />}
      {editing && <PostingEditor {...editing} today={today} onClose={() => setEditing(null)} refresh={refresh} />}
    </section>
  );
}

const resumeLabels = { external: 'External resume', none: 'No resume sent', unknown: 'Unconfirmed resume' };

export function FirstMonth({ data, records, onSelectJob, displayDate }: OpenJob & {
  data: OutcomeWindow;
  records: ApplicationAnalyticsRecord[];
  displayDate: (day: string) => string;
}) {
  const jobs = new Map(records.map(row => [row.job_id, row]));
  const metrics = [
    { label: 'Reached interview', count: data.interview },
    { label: 'Completed interview', count: data.completed },
    { label: 'Substantive reply', count: data.reply },
    { label: 'Confirmed rejection', count: data.rejection },
  ];
  return (
    <section className={panel} aria-labelledby="first-month-title">
      <h3 id="first-month-title" className="font-semibold text-ui-heading">First 30 days after applying</h3>
      <p className="mt-1 text-xs leading-5 text-ui-muted">
        {data.first_date && data.last_date
          ? <>{data.applications} {data.applications === 1 ? 'application' : 'applications'} submitted{' '}
            {data.first_date === data.last_date ? 'on ' + displayDate(data.first_date)
              : 'from ' + displayDate(data.first_date) + ' to ' + displayDate(data.last_date)} with 30 full days observed.</>
          : 'No applications have a complete 30-day window yet.'}
        {' '}Excluded {data.pending} recent and {data.missing_dates} with missing or invalid dates.
      </p>
      <dl className="my-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {metrics.map(({ label, count }) => <div key={label}>
          <dt className="text-xs text-ui-muted">{label}</dt>
          <dd className="mt-1 text-xl font-semibold tabular-nums text-ui-heading">{outcomeRate(count, data.applications)}</dd>
          <dd className="text-xs tabular-nums text-ui-body">{count} of {data.applications}</dd>
        </div>)}
      </dl>
      <p className="text-xs leading-5 text-ui-muted">Each application counts once per outcome through day 29. Scheduled interviews count as reached. Replies exclude acknowledgements and can overlap with rejections. Silence doesn’t count as rejection.</p>
      <p className="mt-1 text-xs text-ui-muted">Active minutes per interview are unavailable without verified effort records.</p>
      {data.resumes.length > 0 && <details className="mt-4 border-t border-ui-line-soft">
        <summary className={disclosure}>Interview results by submitted resume</summary>
        <p className="mb-2 text-xs leading-5 text-ui-muted">Identical files are grouped by fingerprint. Version numbers belong to individual jobs. Small samples and differences between roles make these results unreliable for choosing a winner.</p>
        {data.resumes.map(group => <details key={group.jobs[0].job_id} className="border-t border-ui-line-soft text-xs text-ui-body">
          <summary className="cursor-pointer py-3">
            <span className="font-medium text-ui-heading">{group.kind === 'published' ? 'File ' + group.fingerprint : resumeLabels[group.kind]}</span>
            <span className="ml-2 inline-block tabular-nums">{group.interviews} of {group.jobs.length} reached interview · {outcomeRate(group.interviews, group.jobs.length)}</span>
          </summary>
          {group.jobs.map(job => {
            const record = jobs.get(job.job_id);
            return record && <button key={job.job_id} onClick={() => onSelectJob(job.job_id)}
              className="flex w-full flex-wrap items-center justify-between gap-2 rounded-lg p-2 text-left hover:bg-ui-raised">
              <span className="min-w-0 break-words text-ui-heading">{record.company} · {record.title}</span>
              <span>{job.version && job.version + ' · '}{displayDate(record.applied_date)} · {job.interview ? 'Reached interview' : 'No interview recorded'}</span>
            </button>;
          })}
        </details>)}
      </details>}
    </section>
  );
}
