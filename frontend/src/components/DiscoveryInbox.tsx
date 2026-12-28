import { useEffect, useRef, useState } from 'react';
import { ChevronDown, Inbox, RefreshCw, Settings2 } from 'lucide-react';
import type { Listing, Match } from '../lib/discovery';
import { Matches } from './Discovery';

type Board = { key: string; company: string; industry: string };
type Search = { prompt: string; boards: Board[]; titles: string; exclude: string; locations: string;
  industries: string; modes: string; minimum: number; daily: boolean; hour: number; personalize: boolean;
  use_profile: boolean; local_or_remote: boolean; remote_state: string };
type Lead = Listing & { key: string; source: string; first_seen: string; stale: boolean; published: string; new_today: boolean;
  industry: string; reasons: string[]; matches: Match[]; similar: number; pick: boolean; posted_day: string | null;
  remote_status: 'listed' | 'us' | 'restricted' | 'review' | ''; check_mode: boolean;
  preference_detail: { earned: number; missed: number; net: number; criteria: [string, number | null, number][] };
  preference_score: number | null; points: string; alternatives: { source: string; job_url: string; location: string }[] };
type View = 'all' | 'new' | 'picks';
type InboxData = { revision: number; search: Search; suggestions: Board[]; items: Lead[]; running: boolean; feedback: number;
  view: View; total: number; summary: { new_today: number; picks: number; failed_boards: number;
    pending_boards: number; attempted_day: string | null };
  states: Record<string, string>; profile_available: boolean; feedback_version: string; newest: boolean;
  checks: { source: string; count: number; success_at: string | null; error: string | null }[];
  counts: { active: number; dismissed: number; tracked: number; filtered: number }; offset: number; timezone: string };
type Props = { revision: unknown; open: (id: string) => void; prepare: (listing: Listing) => void };
const control = 'rounded-lg border border-ui-line bg-ui-page px-3 py-2 text-sm text-ui-body';
const button = control + ' inline-flex items-center justify-center gap-2 hover:border-ui-line-amber-500 disabled:opacity-50';
const input = control + ' mt-1 block w-full min-w-0';
const primary = 'rounded-lg bg-ui-fill-amber-600 px-4 py-2 text-sm font-semibold text-ui-on-action disabled:opacity-50';
const accent = 'text-sm font-semibold text-ui-ink-amber-400 hover:underline';
const labels = { titles: 'Job titles', exclude: 'Exclude titles', locations: 'Locations', industries: 'Industries' };
const hosts: Record<string, string> = { 'boards.greenhouse.io': 'greenhouse', 'job-boards.greenhouse.io': 'greenhouse',
  'jobs.lever.co': 'lever', 'jobs.ashbyhq.com': 'ashby' };

function PreferenceDetails({ detail }: { detail: Lead['preference_detail'] }) {
  if (!detail?.criteria.length) return null;
  const { earned, missed, net, criteria } = detail;
  const signed = net > 0 ? '+' + net : String(net);
  return <details className="text-xs leading-5 text-ui-muted">
    <summary className="cursor-pointer font-semibold text-ui-body">Net {signed} · Why this score?</summary>
    <p>{earned} earned − {missed} missed = {signed} net points. Unknowns are skipped.</p>
    <ul>{criteria.map(([name, points, weight]) => <li key={name}>
      {name} · {points == null ? 'Unknown' : points + '/' + weight}
    </li>)}</ul>
  </details>;
}

function boardKey(value: string) {
  const match = value.trim().match(/^https:\/\/([a-z.-]+)\/([\w-]+)(?:[/?#]|$)/);
  if (match && hosts[match[1]] === 'greenhouse' && match[2] === 'embed') {
    return 'greenhouse:' + (new URL(value).searchParams.get('for') ?? '');
  }
  return match && hosts[match[1]] ? hosts[match[1]] + ':' + match[2] : value.trim();
}

function Preferences({ data, save, cancel, busy }: {
  data: InboxData; save: (search: Search) => void; cancel: () => void; busy: boolean;
}) {
  const [draft, set] = useState(data.search);
  const [key, setKey] = useState('');
  const [company, setCompany] = useState('');
  const [industry, setIndustry] = useState('');
  const [message, setMessage] = useState('');
  const available = data.suggestions.filter(s => !draft.boards.some(b => b.key === s.key));
  function add(board: Board) {
    if (!/^(greenhouse|lever|ashby):[A-Za-z0-9][\w-]{0,79}$/.test(board.key) || !board.company.trim()) {
      setMessage('Enter an employer and a supported board URL or provider key.'); return;
    }
    if (draft.boards.some(b => b.key === board.key)) { setMessage('Already included.'); return; }
    set({ ...draft, boards: [...draft.boards, board] });
    setKey(''); setCompany(''); setIndustry(''); setMessage('');
  }
  return <form onSubmit={e => {
    e.preventDefault();
    if (draft.local_or_remote && (!draft.remote_state || !draft.locations.trim())) {
      setMessage('Enter at least one local city and choose a remote work state.'); return;
    }
    if (key || company || industry) { setMessage('Add the board or clear the unfinished row before saving.'); return; }
    save(draft);
  }}>
    <fieldset disabled={busy} className="min-w-0 space-y-5 text-xs text-ui-muted">
      <section className="space-y-2">
        <h4 className="text-sm font-semibold text-ui-heading">HiringCafe · on demand</h4>
        <label className="block">Public search criteria
          <textarea className={input} maxLength={500} value={draft.prompt} rows={2}
            placeholder="Remote analyst jobs in the US posted this week"
            onChange={e => set({ ...draft, prompt: e.target.value })} />
        </label>
        <p>Only this text goes to HiringCafe when you run a search. Leave out personal details. Changing it clears the previous HiringCafe results.</p>
      </section>
      <section className="space-y-3">
        <h4 className="text-sm font-semibold text-ui-heading">Employer boards · {draft.boards.length} / 12</h4>
        <p>Paste a Greenhouse, Lever or Ashby board link, or use a key such as lever:example. Removing a board clears its listings.</p>
        {draft.boards.map(b => <div key={b.key} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-ui-page p-3">
          <div className="min-w-0"><strong className="text-ui-heading">{b.company}</strong> · {b.key} {b.industry}</div>
          <button type="button" className={accent} onClick={() => set({ ...draft,
            boards: draft.boards.filter(row => row !== b), daily: draft.boards.length > 1 && draft.daily })}>Remove</button>
        </div>)}
        {draft.boards.length < 12 && <>
          {!!available.length && <div className="flex flex-wrap items-center gap-2">From local links
            {available.map(b => <button type="button" className={button} key={b.key}
              onClick={() => { setKey(b.key); setCompany(b.company); setIndustry(''); }}>+ {b.company} · {b.key}</button>)}
          </div>}
          <div className="grid items-end gap-2 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_auto]">
            <label>Board URL or key<input className={input} maxLength={500} value={key} onChange={e => setKey(e.target.value)} /></label>
            <label>Employer<input className={input} maxLength={120} value={company} onChange={e => setCompany(e.target.value)} /></label>
            <label>Industry (optional)<input className={input} maxLength={80} value={industry} onChange={e => setIndustry(e.target.value)} /></label>
            <button type="button" className={button} onClick={() => add({ key: boardKey(key), company: company.trim(), industry })}>Add board</button>
          </div>
        </>}
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2"><input type="checkbox" disabled={!draft.boards.length}
            checked={draft.daily} onChange={e => set({ ...draft, daily: e.target.checked })} />Check boards daily</label>
          <select className={control} aria-label="Daily check hour" value={draft.hour}
            onChange={e => set({ ...draft, hour: Number(e.target.value) })}>
            {Array.from({length: 24}, (_, h) => <option key={h} value={h}>{String(h).padStart(2, '0')}:00</option>)}
          </select>{data.timezone}
        </div>
        <p>Requires the local server. If offline at the selected hour, it checks on the next start that day. Only the board key is used to fetch public listings.</p>
      </section>
      <section className="space-y-3">
        <h4 className="text-sm font-semibold text-ui-heading">Local filters · all sources</h4>
        <p>Separate alternatives with commas. Empty fields allow any value. Unknown details stay visible for review. Industry uses your board labels.</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {(Object.keys(labels) as Array<keyof typeof labels>).map(field => <label key={field}>{labels[field]}
            <input className={input} value={draft[field]} maxLength={250} onChange={e => set({ ...draft, [field]: e.target.value })} /></label>)}
          <label>Minimum annual USD<input className={input} type="number" min="0" max="10000000"
            value={draft.minimum || ''} onChange={e => set({ ...draft, minimum: Number(e.target.value) })} /></label>
          <div className="flex flex-wrap items-center gap-3">{!draft.local_or_remote && ['remote', 'hybrid', 'onsite'].map(mode => {
            const modes = draft.modes.split(',').filter(Boolean);
            return <label className="flex items-center gap-1 capitalize" key={mode}><input type="checkbox"
              checked={modes.includes(mode)} onChange={e => set({ ...draft, modes: (e.target.checked ?
                [...modes, mode] : modes.filter(m => m !== mode)).join(',') })} />{mode}</label>;
          })}</div>
        </div>
        <label className="block">Remote work state
          <select className={input} value={draft.remote_state} onChange={e => set({ ...draft, remote_state: e.target.value })}>
            <option value="">Skip US state checks</option>
            {Object.entries(data.states).map(([abbr, name]) => <option key={abbr} value={abbr}>{name} ({abbr})</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={draft.local_or_remote}
          onChange={e => set({ ...draft, local_or_remote: e.target.checked })} />Local cities or remote work</label>
        <p>Enter cities under Locations. This option replaces the work mode filter. Remote jobs outside the selected state stay visible for review.</p>
        <label className="flex items-center gap-2"><input type="checkbox" checked={draft.use_profile}
          onChange={e => set({ ...draft, use_profile: e.target.checked })} />Rank by my local profile</label>
        <p>Uses target roles, career levels and preferred industries locally. No profile data goes to job boards.</p>
        <label className="flex items-center gap-2"><input type="checkbox" checked={draft.personalize}
          onChange={e => set({ ...draft, personalize: e.target.checked })} />Use employer saves and dismissals to break ranking ties</label>
      </section>
      {message && <p role="alert" className="text-ui-ink-red-300">{message}</p>}
      <div className="flex flex-wrap gap-2">
        <button className={primary}>Save preferences</button>
        <button type="button" className={button} onClick={cancel}>Cancel</button>
      </div>
    </fieldset>
  </form>;
}

async function post(path: string, body: unknown = {}) {
  const response = await fetch('/api/discovery/' + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-DoorKnock-Action': 'discovery' },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(response.status === 409 ? 'Search changed or in progress. Refresh and try again.'
    : response.status === 422 ? 'Check search fields and board keys.' : 'Cannot reach the discovery inbox. Check the local server.');
  return response.json();
}

function InboxContent({ revision, open, prepare }: Props) {
  const [data, setData] = useState<InboxData | null>(null);
  const [edit, setEdit] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const request = useRef(0);
  async function load(path = 'inbox', body?: unknown, dismissed = false, offset = 0, newest = data?.newest ?? false,
                      view: View = data?.view ?? 'all') {
    const id = ++request.current;
    setError(''); setBusy(path);
    try {
      if (path === 'decision') await post(path, body);
      const response = path === 'inbox' || path === 'decision'
        ? await post('inbox?dismissed=' + dismissed + '&offset=' + offset + '&newest=' + newest + '&view=' + view) : await post(path, body);
      if (id !== request.current) return;
      if (!response.summary) throw new Error('Restart the local backend to load the updated discovery inbox.');
      setHidden(dismissed); setData(response); setEdit(false);
    } catch (err) {
      if (id === request.current) setError((err as Error).message);
    } finally {
      if (id === request.current) setBusy('');
    }
  }
  useEffect(() => { void load(); }, [revision]);
  useEffect(() => {
    if (!data || (!data.running && !data.search.daily) || busy || edit || error) return;
    const timer = window.setTimeout(() => void load('inbox', undefined, hidden, data.offset), data.running ? 3000 : 60000);
    return () => window.clearTimeout(timer);
  }, [data, busy, edit, hidden, error]);
  const refresh = () => void load('inbox', undefined, hidden, data?.offset);
  const lock = !!busy || data?.running;
  const total = data?.total ?? 0;
  const when = (stamp: string) => new Date(stamp).toLocaleString(undefined, { timeZone: data?.timezone,
    month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
  return <div className="space-y-4 border-t border-ui-line-soft p-4 [overflow-wrap:anywhere]">
    {error && <p role="alert" className="text-sm text-ui-ink-red-300">{error} <button className={accent} onClick={refresh}>Refresh</button></p>}
    {lock && <p role="status" className="text-sm text-ui-muted">{busy === 'run' || data?.running ? 'Checking listings…' : 'Updating inbox…'}</p>}
    {data && (edit ? <Preferences data={data} busy={!!lock} cancel={() => setEdit(false)}
      save={search => void load('settings', { search, revision: data.revision })} /> : <>
      <div className="flex flex-wrap gap-2">
        <button className={button} disabled={lock} onClick={() => setEdit(true)}><Settings2 size={15} />Search preferences</button>
        {!!data.search.prompt && <button className={primary} disabled={lock}
          onClick={() => void load('run', { kind: 'hiringcafe', revision: data.revision })}>Search HiringCafe</button>}
        {!!data.search.boards.length && <button className={primary} disabled={lock}
          onClick={() => void load('run', { kind: 'boards', revision: data.revision })}>Check boards now</button>}
        {!!data.summary.failed_boards && <button className={button} disabled={lock}
          onClick={() => void load('run', { kind: 'retry', revision: data.revision })}>
          Retry failed boards ({data.summary.failed_boards})</button>}
        <button className={button} disabled={!!busy} onClick={refresh}><RefreshCw size={14} />Refresh inbox</button>
      </div>
      {!!data.feedback && <p className="text-xs text-ui-muted">Dismissed links and employer names stay local even after listings disappear.{' '}
        <button className={accent} disabled={lock} onClick={() => {
          if (window.confirm('Clear all ' + data.feedback + ' dismissals, including past listings? This cannot be undone.')) {
            void load('clear-dismissals', { revision: data.revision, count: data.feedback, feedback_version: data.feedback_version });
          }
        }}>Clear dismissal history ({data.feedback})</button>
      </p>}
      {!data.search.prompt && !data.search.boards.length && !data.checks.length ? <p className="text-sm text-ui-muted">
        Set a HiringCafe search or add employer boards in Search preferences. Nothing runs until you choose a source.</p> : <>
        <div className="space-y-1 text-xs text-ui-muted">
          {data.search.prompt && <p>HiringCafe · {data.search.prompt}</p>}
          {data.search.local_or_remote && <p>{data.search.locations} or remote from {data.search.remote_state}</p>}
          {data.search.use_profile && !data.profile_available && <p>No career preferences available. Using local filters only.</p>}
          <p>{data.search.daily ? 'Daily at ' + String(data.search.hour).padStart(2, '0') + ':00' : 'Daily checks off'} · {data.timezone}</p>
          {!!data.summary.pending_boards && <p>{data.summary.pending_boards} employer boards have not been checked.</p>}
          {data.search.daily && data.summary.attempted_day && <p>Board check counted for {data.summary.attempted_day}</p>}
          {data.checks.some(c => c.error) && <p role="status" className="text-ui-ink-amber-400">
            Some sources failed. Previous results from those sources are excluded from new listings and picks.
          </p>}
          {data.checks.map(row => <p key={row.source} className={row.error ? 'text-ui-ink-amber-400' : ''}>
            {row.source} · {row.error && row.error + ' · '}{row.success_at ? row.count + ' listings as of ' + when(row.success_at) : 'No results available'}
          </p>)}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs text-ui-muted">
          {(['all', 'new', 'picks', 'dismissed'] as const).map(tab => {
            const label = tab === 'all' ? 'Inbox (' + data.counts.active : tab === 'dismissed' ? 'Dismissed (' + data.counts.dismissed
              : tab === 'new' ? 'New today (' + data.summary.new_today : 'Picks (' + data.summary.picks;
            return <button key={tab} className={button + ' aria-pressed:border-ui-line-amber-500 aria-pressed:bg-ui-fill-amber-950/20'} disabled={lock}
              aria-pressed={hidden ? tab === 'dismissed' : tab === data.view}
              onClick={() => void load('inbox', undefined, tab === 'dismissed', 0, data.newest, tab === 'dismissed' ? 'all' : tab)}>
              {label})</button>;
          })}
          {data.counts.tracked} tracked · {data.counts.filtered} filtered
          {!!total && <label>Sort by{' '}
            <select className={control} disabled={lock} value={data.newest ? 'newest' : 'ranked'}
              onChange={e => void load('inbox', undefined, hidden, 0, e.target.value === 'newest')}>
              <option value="ranked">{hidden ? 'Recommended order' : 'Picks first'}</option>
              <option value="newest">Newest first</option>
            </select>
          </label>}
        </div>
        {data.view === 'new' && <p className="text-xs text-ui-muted">First seen in the current snapshots today in {data.timezone}. Posting dates may be earlier.</p>}
        {!total && <p className="text-sm text-ui-muted">{hidden ? 'No dismissed listings in the latest results.' :
          data.view === 'new' ? 'No new matches from successful checks today.' :
          data.view === 'picks' ? 'No picks. Review the inbox for missing details or source errors.' :
          data.checks.length && data.checks.every(c => c.error) ? 'Search unavailable. Check the source errors above.' :
          !data.checks.length ? 'Run a search to see matches here.' : 'No current matches. Review filters and source status.'}</p>}
        {!!total && !hidden && <details className="text-xs leading-5 text-ui-muted">
          <summary className="cursor-pointer font-semibold text-ui-body">How today's picks and preference scores work</summary>
          Up to five different roles from the latest results. Older, uncertain or previously tracked matches may need review.
          <p>Picks first prioritizes source health and freshness, remote eligibility signals and fewer unknown filters.
            Next come net points, employer feedback, posting day and first seen time. Newest first sorts by posting day and keeps the same picks. Missing and future dates go last.</p>
          <p>The percentage covers known preferences only. Ranking uses earned points minus missed points.
            For example, 7/9 (78%) earns +5 net, ahead of 4/4 (100%) at +4 when earlier factors match.</p>
          <p>Target role is worth 4 points, career level 2 and industry 1. Pay earns 2 points for meeting your minimum or 1 for a range that reaches it. Missing details are skipped.</p>
          Review the posting for eligibility. Request an AI Fit Score separately using the full description.
        </details>}
        {data.items.map(job => <article className="space-y-2 rounded-xl border border-ui-line-soft p-4 text-sm" key={job.key}>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ui-muted">
            <span>{job.source} · {job.posted_day ? 'Posted ' + job.posted_day : 'First seen ' + when(job.first_seen)}</span>
            {job.stale && <strong className="text-ui-ink-amber-400">Previous results · check source</strong>}
          </div>
          <div className="flex flex-wrap gap-2 text-xs font-semibold text-ui-ink-amber-400">
            {job.pick && <span className="rounded-md border border-ui-line-amber-500 px-2 py-1">Today’s pick</span>}
            {job.new_today && !hidden && <span className="py-1">First seen today</span>}
            {job.preference_score != null && <span className="py-1">Preferences {job.preference_score}% · {job.points} points</span>}
          </div>
          <h4 className="font-semibold text-ui-heading">{job.title}</h4>
          <PreferenceDetails detail={job.preference_detail} />
          <p>{[job.company, job.location, job.workplace, job.industry].filter(Boolean).join(' · ')}</p>
          {(job.minimum || job.maximum) && <p>{job.minimum ? '$' + job.minimum.toLocaleString() : 'Up to '}
            {job.maximum ? (job.minimum ? ' – ' : '') + '$' + job.maximum.toLocaleString() : '+'} USD / year</p>}
          {!!job.reasons.length && <p className="text-xs text-ui-muted">{job.reasons.join(' · ')}</p>}
          {job.remote_status && <p className="text-xs font-medium text-ui-ink-amber-400">
            {job.remote_status === 'restricted' ? 'Listed restrictions appear to exclude ' + data.search.remote_state :
              job.remote_status === 'review' ? 'Check whether remote work is available in ' + data.search.remote_state :
              job.remote_status === 'listed' ? data.search.remote_state + ' appears in the listing. Confirm eligibility.' :
              'US remote · state eligibility unconfirmed'}
          </p>}
          {job.check_mode && <p className="text-xs text-ui-muted">Work mode unconfirmed</p>}
          {!!job.similar && <details className="text-xs">
            <summary className="cursor-pointer text-ui-ink-amber-400">Same employer and title · {job.similar} other {job.similar === 1 ? 'listing' : 'listings'}</summary>
            <p className="mt-1 text-ui-muted">Compare locations and requisitions before saving. Showing up to five links.</p>
            {job.alternatives.map(other => <a key={other.job_url} href={other.job_url} target="_blank" rel="noopener noreferrer"
              className="block py-1 underline">{other.source} · {other.location || 'Location unknown'} ↗</a>)}
          </details>}
          {!!job.matches.length && <details><summary className="cursor-pointer text-ui-ink-amber-400">Possible duplicate · review history</summary>
            <Matches matches={job.matches} open={open} /></details>}
          <div className="flex flex-wrap items-center gap-3 pt-1">
            {!hidden && <button className={primary} disabled={lock} onClick={() => prepare(job)}>Review &amp; save</button>}
            <a className={accent} href={job.job_url} target="_blank" rel="noopener noreferrer">View posting ↗</a>
            <button className={button} disabled={lock} onClick={() => void load('decision', { key: job.key, dismiss: !hidden }, hidden, data.offset)}>
              {hidden ? 'Restore' : 'Dismiss'}</button>
          </div>
        </article>)}
        {total > 20 && <div className="flex items-center gap-3 text-sm">
          <button disabled={lock || !data.offset} className={button} onClick={() => void load('inbox', undefined, hidden, data.offset-20)}>Previous</button>
          {data.offset+1}–{data.offset+data.items.length} of {total}
          <button disabled={lock || data.offset+20 >= total} className={button} onClick={() => void load('inbox', undefined, hidden, data.offset+20)}>Next</button>
        </div>}
      </>}
    </>)}
  </div>;
}

export function DiscoveryInbox(props: Props) {
  const [active, setActive] = useState(false);
  return <details onToggle={e => setActive(e.currentTarget.open)}
    className="group mb-3 rounded-2xl border border-ui-line-soft bg-ui-panel text-ui-body">
    <summary className="flex cursor-pointer list-none items-center gap-3 p-4">
      <Inbox size={18} className="shrink-0 text-ui-ink-amber-400" />
      <div className="flex-1"><h3 className="font-semibold text-ui-heading">Discovery Inbox</h3>
        <p className="text-xs text-ui-muted">Search HiringCafe or schedule daily employer board checks.</p>
      </div>
      <ChevronDown size={16} className="group-open:rotate-180" />
    </summary>
    {active && <InboxContent {...props} />}
  </details>;
}
