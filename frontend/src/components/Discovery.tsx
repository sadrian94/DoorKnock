import { useEffect, useState } from 'react';
import { ChevronDown, Search } from 'lucide-react';
import { parseListings, type Comparison, type Listing, type Match, type RecordSummary, type SearchResult } from '../lib/discovery';

const control = 'min-w-0 rounded-lg border border-ui-line bg-ui-page px-3 py-2 text-sm text-ui-body';
const link = 'text-xs font-semibold text-ui-ink-amber-400 hover:underline';
const labels = { new: 'No match found', existing: 'Already tracked', review: 'Check details', repeated: 'Repeated link', invalid: 'Invalid HTTPS link' };
type Search = { query: string; stage: string; duplicates_only: boolean; offset: number };
type Request = Search | { listings: Listing[] };
type Result = { request: Search; rows: SearchResult[]; total: number } | { listings: Listing[]; rows: Comparison[] };

function Summary({ item }: { item: RecordSummary }) {
  return <>
    <span className="font-semibold text-ui-heading">{[item.company, item.title].filter(Boolean).join(' · ') || 'Listing'}</span>
    <span className="block mt-1 text-xs text-ui-muted">
      {[item.location, item.stage?.replaceAll('_', ' '), item.applied_date && 'Applied ' + item.applied_date].filter(Boolean).join(' · ')}
    </span>
  </>;
}

export function Matches({ matches, open }: { matches: Match[]; open: (id: string) => void }) {
  return matches.map(item => (
    <div key={item.id ?? item.line} className="mt-2 flex flex-wrap items-center justify-between gap-2 border-l-2 border-ui-line-amber-500 pl-3 text-sm [overflow-wrap:anywhere]">
      <div className="min-w-0">
        {item.line && <span className="text-xs text-ui-muted">Row {item.line} · </span>}
        <Summary item={item} />
        <p className="mt-1 text-xs text-ui-body">{item.reasons.join(' · ')}</p>
      </div>
      {item.id && <button type="button" className={link} onClick={() => open(item.id!)}>Open record</button>}
    </div>
  ));
}

export function Discovery({ open, prepare, revision }: {
  open: (id: string) => void; prepare: (listing: Listing) => void; revision: unknown;
}) {
  const [batch, setBatch] = useState(false);
  const [query, setQuery] = useState('');
  const [stage, setStage] = useState('');
  const [stages, setStages] = useState<string[]>([]);
  const [duplicates, setDuplicates] = useState(false);
  const [input, setInput] = useState('');
  const [request, setRequest] = useState<Request | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  function reset() {
    setRequest(null); setResult(null); setError(''); setPending(false);
  }

  useEffect(() => {
    if (!request) return;
    const controller = new AbortController();
    const { signal } = controller;
    async function run(payload: Request) {
      setPending(true); setError(''); setResult(null);
      try {
        const response = await fetch('/api/jobs/discovery', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal,
        });
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (signal.aborted) return;
        if ('listings' in payload) setResult({ listings: payload.listings, rows: data.results });
        else {
          if (payload.offset > 0 && payload.offset >= data.total) {
            setRequest({ ...payload, offset: 0 });
            return;
          }
          setStages(data.stages);
          setResult({ request: payload, rows: data.results, total: data.total });
        }
      } catch {
        if (!signal.aborted) setError('Could not check local records. Retry before importing.');
      } finally {
        if (!signal.aborted) setPending(false);
      }
    }
    void run(request);
    return () => controller.abort();
  }, [request, revision]);

  return <details className="group mb-6 rounded-2xl border border-ui-line-soft bg-ui-panel text-ui-body">
    <summary className="flex cursor-pointer list-none items-center gap-3 p-4">
      <Search size={18} className="shrink-0 text-ui-ink-amber-400" />
      <div className="flex-1">
        <h3 className="font-semibold text-ui-heading">Job discovery</h3>
        <p className="text-xs text-ui-muted">Search every stage or check new links before importing.</p>
      </div>
      <ChevronDown size={16} className="group-open:rotate-180" />
    </summary>
    <div className="border-t border-ui-line-soft p-4">
      <div className="mb-4 flex flex-wrap gap-2">
        {['Search history', 'Check new links'].map((label, index) =>
          <button key={label} aria-pressed={batch === !!index} className={control + ' aria-pressed:border-ui-line-amber-500 aria-pressed:text-ui-ink-amber-400'}
            onClick={() => { reset(); setBatch(!!index); }}>{label}</button>)}
      </div>
      <form className="flex flex-wrap items-center gap-3" onSubmit={e => {
        e.preventDefault();
        try {
          setRequest(batch ? { listings: parseListings(input) } : { query, stage, duplicates_only: duplicates, offset: 0 });
        } catch (err) { reset(); setError((err as Error).message); }
      }}>
        {batch ? <label className="w-full text-xs text-ui-muted">
          Paste up to 50 public HTTPS links, one per line. Spreadsheet columns in order — URL, title, company, location. Only the URL is required. Leave out private or signed links.
          <textarea aria-label="New listings" rows={4} className={control + ' mt-2 block w-full'} value={input}
            onChange={e => { reset(); setInput(e.target.value); }} placeholder="https://example.org/jobs/123" />
        </label> : <>
          <input type="search" maxLength={300} aria-label="Search all job descriptions" className={control + ' flex-auto'}
            placeholder="Skill, title, company, city or source" value={query} onChange={e => { reset(); setQuery(e.target.value); }} />
          <select aria-label="History stage" className={control} value={stage} onChange={e => { reset(); setStage(e.target.value); }}>
            <option value="">All stages</option>
            {Array.from(new Set([...stages, 'saved', 'applied', 'closed', stage])).filter(Boolean).map(s => <option value={s} key={s}>{s.replaceAll('_', ' ')}</option>)}
          </select>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={duplicates} onChange={e => { reset(); setDuplicates(e.target.checked); }} />Possible duplicates only</label>
        </>}
        <button disabled={pending} className="rounded-lg bg-ui-fill-amber-600 px-4 py-2 text-sm font-semibold text-ui-on-action">{pending ? 'Checking…' : batch ? 'Compare links' : 'Search all jobs'}</button>
      </form>
      <p className="mt-3 text-xs text-ui-muted">Local comparison only. No websites opened, AI calls or automatic imports. A match alone does not prove you applied.</p>
      {error && <p role="alert" className="mt-3 text-sm text-ui-ink-red-300">{error}</p>}
      {result && ('listings' in result ? <>
        <p role="status" className="mt-4 text-sm">{Object.entries(labels).map(([key, label]) => {
          const count = result.rows.filter(row => row.status === key).length;
          return count ? count + ' ' + label.toLowerCase() : '';
        }).filter(Boolean).join(' · ')}</p>
        {result.rows.map(row => {
          const listing = result.listings[row.line - 1];
          return <article key={row.line} className="mt-3 rounded-xl border border-ui-line-soft p-3 text-sm [overflow-wrap:anywhere]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong>{row.line}. {labels[row.status]}</strong>
              {['new','review'].includes(row.status) && <button className={link} onClick={() => prepare(listing)}>Prepare import</button>}
            </div>
            <p className="mt-1 text-xs text-ui-muted">{[listing.company, listing.title, listing.location, listing.job_url].filter(Boolean).join(' · ')}</p>
            <Matches matches={row.matches} open={open} />
          </article>;
        })}
      </> : <>
        <div role="status" className="mt-4 flex gap-4 text-sm">
          {result.total ? (result.request.offset + 1) + '–' + (result.request.offset + result.rows.length) + ' of ' + result.total : 'No matching jobs'}
          {[-20, 20].map(step => {
            const offset = result.request.offset + step;
            return offset >= 0 && offset < result.total && <button key={step} className={link}
              onClick={() => setRequest({ ...result.request, offset })}>{step < 0 ? 'Previous' : 'Next'}</button>;
          })}
        </div>
        {result.rows.map(item => <article key={item.id} className="mt-3 border-t border-ui-line-soft pt-3 text-sm [overflow-wrap:anywhere]">
          <button className="text-left hover:underline" onClick={() => open(item.id!)}><Summary item={item} /></button>
          {item.related_count > 0 && <details className="mt-1">
            <summary className={link + ' cursor-pointer'}>{item.related_count} possible matches{item.related_count > 5 && ' · showing first 5'}</summary>
            <Matches matches={item.matches} open={open} />
          </details>}
        </article>)}
      </>)}
    </div>
  </details>;
}
