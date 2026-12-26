import { FitScore } from './FitScore';
import { ArrowUpRight } from 'lucide-react';
import { useState } from 'react';
import type { ApplicationAnalyticsRecord, DashboardSummary, ShortlistRole } from '../types';
import { roleGuidance } from '../lib/jobIntelligence';
import { ageDays, prioritize } from '../lib/priorities';
import { loadPreferences, PostingEditor, PreferenceEditor, SkillReview } from './ShortlistControls';

const panel = 'dashboard-surface min-w-0 rounded-2xl border border-ui-line-soft bg-ui-panel/70 p-4 sm:p-5';
const disclosure = 'cursor-pointer py-3 text-sm font-medium text-ui-body hover:text-ui-heading';
type OpenJob = { onSelectJob: (id: string) => void };

export function DailyShortlist({ data: { ranked, review, demand }, applied, onSelectJob, today, refresh }: OpenJob & {
  data: NonNullable<DashboardSummary['shortlist']>;
  applied: ApplicationAnalyticsRecord[];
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
          <FitScore score={role.fit} />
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
      {demand && <SkillReview demand={demand} roles={[...ranked, ...review, ...applied]} onSelectJob={onSelectJob} />}
      {editing && <PostingEditor {...editing} today={today} onClose={() => setEditing(null)} refresh={refresh} />}
    </section>
  );
}
