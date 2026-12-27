import { useState } from 'react';
import type { PostingFacts, ShortlistRole, SkillDemand } from '../types';
import { defaults, parsePreferences, skillEvidence, skillNextStep, type Preferences, type SkillStatus } from '../lib/priorities';
import { DashboardWorkspace, workspaceButton } from './DashboardWorkspace';

const input = 'mt-1 block w-full min-w-0 rounded-lg border border-ui-line bg-ui-page p-2 text-sm text-ui-heading';
const grid = 'grid grid-cols-1 gap-3 sm:grid-cols-2';
const primary = 'rounded-lg bg-ui-fill-amber-600 px-3 py-2 text-xs font-semibold text-ui-on-action';
const preferenceKey = 'doorknock.shortlist.preferences.v1';
const skillKey = 'doorknock.shortlist.skills.v1';

export function loadPreferences() {
  try { return parsePreferences(localStorage.getItem(preferenceKey)); }
  catch { return defaults; }
}

export function PreferenceEditor({ prefs, onChange }: { prefs: Preferences; onChange: (p: Preferences) => void }) {
  const [trigger, open] = useState<HTMLButtonElement | null>(null);
  const [error, setError] = useState(false);
  const [draft, setDraft] = useState(prefs);
  function save(value: Preferences) {
    try {
      if (value === defaults) localStorage.removeItem(preferenceKey);
      else localStorage.setItem(preferenceKey, JSON.stringify(value));
      onChange(value);
      open(null);
    } catch { setError(true); }
  }
  return <>
    <button className={workspaceButton} onClick={e => { setError(false); setDraft(prefs); open(e.currentTarget); }}>Ranking preferences</button>
    <DashboardWorkspace id="ranking" title="Ranking preferences" size="compact" open={!!trigger} trigger={trigger}
      description="Saved in this browser only. These preferences never populate application forms."
      dirty={draft !== prefs} onClose={() => open(null)}>
      <form className="space-y-4 p-5 text-sm text-ui-body" onSubmit={e => { e.preventDefault(); save(draft); }}>
        <label className="flex items-center gap-2 font-semibold text-ui-heading">
          <input type="checkbox" checked={draft.enabled} onChange={e => setDraft({ ...draft, enabled: e.target.checked })} />
          Use personalized ranking
        </label>
        <p className="text-xs text-ui-muted">Enter comma-separated alternatives. Leave any field blank to ignore it.</p>
        <div className={grid}>
          {([['roles', 'Job title keywords'], ['industries', 'Industries'], ['locations', 'Locations']] as const).map(([key, label]) =>
            <label key={key}>{label}<input className={input} maxLength={300} value={draft[key]}
              onChange={e => setDraft({ ...draft, [key]: e.target.value })} /></label>)}
          <label>Work mode<select className={input} value={draft.workplace} onChange={e => setDraft({ ...draft, workplace: e.target.value })}>
            <option value="">Any</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="onsite">On-site</option>
          </select></label>
          <label>Minimum pay in USD<input className={input} type="number" min="0.01" step="0.01" value={draft.minimum}
            onChange={e => setDraft({ ...draft, minimum: e.target.value })} /></label>
          <label>Pay period<select className={input} value={draft.period} onChange={e => setDraft({ ...draft, period: e.target.value as Preferences['period'] })}>
            <option value="year">Per year</option><option value="hour">Per hour</option>
          </select></label>
          <label>Prefer postings up to<select className={input} value={draft.freshDays} onChange={e => setDraft({ ...draft, freshDays: e.target.value })}>
            <option value="">Any age</option>{[7, 14, 30].map(n => <option key={n} value={n}>{n} days old</option>)}
          </select></label>
        </div>
        <p className="text-xs leading-5 text-ui-muted">Fit carries 35 points, title and industry 20, location, work mode and pay 10, and publication age 10. Each group averages its known preferences. Unavailable groups drop out and the result scales to 100. Only confirmed minimum pay with the same period is comparable.</p>
        {error && <p role="alert">Browser storage is unavailable. Changes were not saved.</p>}
        <div className="flex flex-wrap gap-2"><button className={primary}>Save preferences</button>
          <button className={workspaceButton} type="button" onClick={() => save(defaults)}>Clear preferences</button></div>
      </form>
    </DashboardWorkspace>
  </>;
}

export function PostingEditor({ role, trigger, today, onClose, refresh }: {
  role: ShortlistRole; trigger: HTMLButtonElement; today: string; onClose: () => void; refresh: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState('');
  const facts = role.facts ?? {};
  async function save(form: HTMLFormElement) {
    const data = new FormData(form);
    const field = (name: string) => String(data.get(name) ?? '').trim() || undefined;
    const minimum = field('minimum');
    const next: PostingFacts = {
      industry: field('industry'), published_on: field('published'), verified_open_on: field('verified'),
      minimum_usd: minimum ? Number(minimum) : undefined, period: minimum ? field('period') as PostingFacts['period'] : undefined,
    };
    if (minimum && !next.period) return setError('Choose the published pay period.');
    if (next.published_on && next.verified_open_on && next.published_on > next.verified_open_on)
      return setError('The open check must be on or after publication.');
    setBusy(true);
    try {
      const response = await fetch('/api/jobs/' + encodeURIComponent(role.job_id) + '/posting-facts', {
        method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-DoorKnock-Action': 'posting-facts' },
        body: JSON.stringify({ previous: facts, facts: next }),
      });
      if (response.status === 409) return setError('Stored details changed or could not be read. Nothing was overwritten. Close and refresh before editing.');
      if (!response.ok) throw new Error();
      onClose();
      refresh();
    } catch { setError('Unable to save. Check the dates and your local DoorKnock connection.'); }
    finally { setBusy(false); }
  }
  return <DashboardWorkspace id="posting-facts" title="Posting details" description={role.company + ' · ' + role.title}
    size="compact" open trigger={trigger} busy={busy} dirty={dirty} onClose={onClose}>
    <form className="space-y-4 p-5 text-sm text-ui-body" onChange={() => setDirty(true)}
      onSubmit={e => { e.preventDefault(); void save(e.currentTarget); }}>
      <p>Enter only details you verified for this listing. Leave unknowns blank. Clearing a value removes it from this local record.</p>
      <fieldset disabled={busy} className={grid}>
        <label>Published on<input type="date" className={input} name="published" min="2000-01-01" max={today} defaultValue={facts.published_on} /></label>
        <label>Last verified open<input type="date" className={input} name="verified" min="2000-01-01" max={today} defaultValue={facts.verified_open_on} /></label>
        <label>Industry<input className={input} name="industry" maxLength={100} defaultValue={facts.industry} /></label>
        <label>Listed minimum in USD<input className={input} name="minimum" type="number" min="0.01" step="0.01" defaultValue={facts.minimum_usd} /></label>
        <label>Listed pay period<select className={input} name="period" defaultValue={facts.period ?? ''}>
          <option value="">Unknown</option><option value="year">Per year</option><option value="hour">Per hour</option>
        </select></label>
      </fieldset>
      <p className="text-xs text-ui-muted">This updates shortlist details only. Original imported pay and application history stay unchanged.</p>
      {error && <p role="alert">{error}</p>}
      <button className={primary} disabled={busy || !dirty}>{busy ? 'Saving…' : 'Save posting details'}</button>
    </form>
  </DashboardWorkspace>;
}

export const statuses = { unreviewed: 'Not reviewed', evidence: 'Have evidence', missing: 'Need evidence', gap: 'Confirmed skill gap' };

export function loadStatuses(): Map<string, SkillStatus> {
  try {
    const rows = new Map<string, SkillStatus>(JSON.parse(localStorage.getItem(skillKey) ?? '[]'));
    return new Map([...rows].filter(([, value]) => Object.hasOwn(statuses, value)));
  } catch { return new Map(); }
}

export function SkillReview({ demand, roles, onSelectJob }: {
  demand: SkillDemand; roles: Pick<ShortlistRole, 'job_id' | 'title' | 'company'>[]; onSelectJob: (id: string) => void;
}) {
  const [skills, setSkills] = useState(loadStatuses);
  const [error, setError] = useState(false);
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [limit, setLimit] = useState(8);
  const titles = new Map(roles.map(r => [r.job_id, r.company + ' · ' + r.title]));
  function update(keys: string[], value: SkillStatus) {
    const next = new Map(skills);
    for (const key of keys) next.delete(key);
    if (value !== 'unreviewed') next.set(keys[0], value);
    try {
      localStorage.setItem(skillKey, JSON.stringify([...next]));
      setSkills(next);
      setError(false);
    } catch { setError(true); }
  }
  const rows = demand.skills.filter(skill => {
    const { status, keys } = skillEvidence(skills, skill);
    return (filter === 'all' || status === filter) && keys.some(key => key.includes(search.trim().toLowerCase()));
  });
  return <details className="mt-3 border-t border-ui-line-soft text-xs text-ui-body">
    <summary className="cursor-pointer py-3 text-sm font-medium">Skill gaps · {demand.skills.filter(s => s.job_ids.length >= 2).length} recurring skills</summary>
    <p className="leading-5 text-ui-muted">Required skills found for {demand.covered} of {demand.postings} listings across all time. Includes eligible saved jobs and dated applications, even after closure. Repeated listing links count once. Mark your own evidence below. These notes stay in this browser.</p>
    {error && <p role="alert">Browser storage unavailable. Your last change was not saved.</p>}
    {demand.skills.length > 0 && <div className="my-3 grid gap-3 sm:grid-cols-2">
      <label>Search skills<input type="search" className={input} value={search} placeholder="Excel, Power BI, UAT…"
        onChange={e => { setSearch(e.target.value); setLimit(8); }} /></label>
      <label>Show skills<select className={input} value={filter} onChange={e => { setFilter(e.target.value); setLimit(8); }}>
      <option value="all">All skills</option>{Object.entries(statuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
    </select></label></div>}
    {!rows.length && <p className="mt-2">{demand.skills.length ? 'No skills in this view.' : 'No structured skill requirements yet. Review saved job analyses first.'}</p>}
    {rows.slice(0, limit).map(skill => {
      const { key, label, job_ids: jobs, aliases } = skill;
      const { status, conflict, keys } = skillEvidence(skills, skill);
      const action = skillNextStep(status, jobs.length);
      return <div key={key} className="grid items-start gap-2 border-t border-ui-line-soft py-3 sm:grid-cols-[1fr_14rem]">
        <div className="min-w-0"><details>
          <summary className="cursor-pointer break-words py-2 font-semibold text-ui-heading">{label} · {jobs.length} {jobs.length === 1 ? 'posting' : 'postings'}</summary>
          {!!aliases?.length && <p className="text-ui-muted">Also matches {aliases.join(', ')}</p>}
          {jobs.map(id => <button key={id} className="block w-full break-words py-2 text-left text-ui-ink-amber-400" onClick={() => onSelectJob(id)}>{titles.get(id)}</button>)}
        </details>{action && <p className="leading-5 text-ui-muted">{action}</p>}</div>
        <select className={input} aria-label={'Evidence for ' + label} value={conflict ? 'conflict' : status} onChange={e => update(keys, e.target.value as SkillStatus)}>
          {conflict && <option value="conflict" disabled>Conflicting notes · review</option>}
          {Object.entries(statuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>;
    })}
    {rows.length > limit && <button className={workspaceButton} onClick={() => setLimit(limit + 8)}>Show more skills</button>}
  </details>;
}
