import { useState } from 'react';
import { ArrowUpRight, ClipboardCheck } from 'lucide-react';
import type { ApplicationAnalytics, RecordReviewItem } from '../types';
import { DashboardWorkspace, workspaceButton } from './DashboardWorkspace';

type Mode = 'history' | 'archive' | 'confirm' | 'undo';
const caption = (value: string) => value === 'knocked' ? 'contacted' : value.replaceAll('_', ' ');
const primary = 'rounded-lg bg-ui-fill-amber-600 px-4 py-2 text-xs font-semibold text-ui-on-action disabled:opacity-50';

export function RecordReview({ data, openTimeline, refresh, disabled }: {
  data: ApplicationAnalytics; openTimeline: (job: string) => void;
  refresh: () => Promise<void>; disabled: boolean;
}) {
  const [trigger, setTrigger] = useState<HTMLButtonElement | null>(null);
  const [mode, setMode] = useState<Mode>('history');
  const [chosen, setChosen] = useState<RecordReviewItem[]>([]);
  const [undoPreview, setUndoPreview] = useState<ApplicationAnalytics['archive_undo']>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const issues = data.record_reviews ?? [];
  const history = issues.filter(row => !row.can_archive);
  const eligible = issues.filter(row => row.can_archive);
  const undo = data.archive_undo;
  const canUndo = !!undoPreview && undoPreview.batch_id === undo?.batch_id;
  const locked = disabled || busy;
  const close = () => { setTrigger(null); setChosen([]); setError(''); };
  const move = (target: Mode) => { setMode(target); setError(''); };
  const rows = mode === 'history' ? history : mode === 'confirm' ? chosen : eligible;
  const stale = chosen.some(item => !eligible.includes(item));

  async function save() {
    const reversing = mode === 'undo';
    if (locked || (reversing ? !canUndo : stale || !chosen.length || mode !== 'confirm')) return;
    setBusy(true); setError(''); setNotice('');
    const path = '/api/pipeline/archive-review' + (reversing ? '/' + undoPreview!.batch_id + '/undo' : '');
    try {
      const response = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-DoorKnock-Action': 'archive-review' },
        body: reversing ? undefined : JSON.stringify({
          items: chosen.map(({ application_id, job_id, status, outcome, closed_on, application_version, job_version }) =>
            ({ application_id, job_id, status, outcome, closed_on, application_version, job_version })),
        }),
      });
      if (response.status === 409) {
        setChosen([]); setMode('history');
        setError('A record changed. Nothing was updated. Review the refreshed list.');
        await refresh();
        return;
      }
      if (!response.ok) throw new Error();
      const { count } = await response.json();
      setNotice((reversing ? 'Restored previous job status for ' : 'Archived ') + count
        + (count === 1 ? ' job.' : ' jobs.') + ' Application history unchanged.');
      close();
      await refresh();
    } catch {
      setError('Could not verify the change. Refresh the dashboard before retrying.');
    } finally { setBusy(false); }
  }

  if (!issues.length && !undo && !notice && !trigger) return null;
  return <>
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-ui-line-soft bg-ui-panel p-4 text-xs">
      <ClipboardCheck className="h-5 w-5 text-ui-ink-amber-400" aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <h4 className="text-sm font-semibold text-ui-heading">Record consistency</h4>
        <p className="mt-1 text-ui-muted">{history.length} need review · {eligible.length} ready to archive</p>
        {notice && <p className="mt-1 text-ui-body" role="status">{notice}</p>}
      </div>
      {!!issues.length && <button disabled={locked} className={workspaceButton}
        onClick={e => { setTrigger(e.currentTarget); move(history.length ? 'history' : 'archive'); }}>Review records ({issues.length})</button>}
      {undo && <button disabled={locked} className={workspaceButton}
        onClick={e => { setTrigger(e.currentTarget); setUndoPreview(undo); move('undo'); }}>Undo last archive ({undo.batch_size})</button>}
    </div>
    <DashboardWorkspace id="record-review" title={mode === 'undo' ? 'Undo last archive' : 'Review application records'}
      description="Archive changes affect job visibility only. Stages, outcomes, dates and reminders stay unchanged."
      size="compact" open={!!trigger} trigger={trigger} onClose={close} busy={busy}>
      <div className="space-y-4 p-4 text-sm text-ui-body sm:p-6">
        {error && <p role="alert" className="text-ui-ink-red-300">{error}</p>}
        {mode === 'undo' ? <>
          <p>Restore the previous status for every job in this batch.</p>
          {!canUndo && <p role="alert">The batch changed. Close this preview and review the latest records.</p>}
          <ul className="divide-y divide-ui-line-soft">{undoPreview?.items.map((item, i) =>
            <li className="break-words py-3" key={i}>{item.company} · {item.title}
              <span className="block text-xs text-ui-muted">Archived → {caption(item.previous_status)}</span></li>)}</ul>
          <button disabled={locked || !canUndo} className={primary} onClick={() => void save()}>Restore previous statuses</button>
        </> : <>
          {mode !== 'confirm' && <nav aria-label="Record issues" className="flex flex-wrap gap-2">
            {(['history', 'archive'] as const).map(tab => <button key={tab} aria-pressed={mode === tab}
              className={workspaceButton + ' aria-pressed:border-ui-line-amber-500 aria-pressed:text-ui-ink-amber-400'}
              onClick={() => move(tab)}>{tab === 'history' ? 'Check history (' + history.length + ')' : 'Ready to archive (' + eligible.length + ')'}</button>)}
          </nav>}
          {mode === 'history' ? <p>Check the timeline before correcting a stage or closing outcome. Use Update progress only if you can confirm what happened and when. Leave unknown results open for review.</p>
            : mode === 'confirm' ? <p>Confirm these {chosen.length} closed jobs should be archived. All selected changes must succeed together.</p>
            : <p>These applications are closed with a recorded outcome. Select the job listings to move to Archived.</p>}
          {mode === 'archive' && !!rows.length && <button className={workspaceButton} onClick={() =>
            setChosen(chosen.length === Math.min(100, rows.length) ? [] : rows.slice(0, 100))}>
            {chosen.length === Math.min(100, rows.length) ? 'Clear selection' : rows.length > 100 ? 'Select first 100' : 'Select all'}</button>}
          {stale && <p role="alert">Dashboard changed. <button className="underline" onClick={() => { setChosen([]); move('archive'); }}>Review again</button></p>}
          {!rows.length && <p>No records in this group.</p>}
          <ul className="divide-y divide-ui-line-soft">{rows.map(row =>
            <li key={row.application_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <label className="flex min-w-0 flex-1 items-start gap-3">
                {mode === 'archive' && <input type="checkbox" className="mt-1" checked={chosen.includes(row)}
                  disabled={chosen.length >= 100 && !chosen.includes(row)}
                  onChange={e => setChosen(e.target.checked ? [...chosen, row] : chosen.filter(r => r !== row))} />}
                <span className="min-w-0 break-words">
                  <strong className="text-ui-heading">{row.company}</strong> · {row.title}
                  <span className="mt-1 block text-xs text-ui-muted">
                    Stage: {caption(row.stage)} · {row.outcome ? caption(row.outcome) : 'Outcome unknown'}
                    {row.closed_on ? ' · Last closure ' + row.closed_on : row.stage === 'closed' && ' · Closure date unverified'}
                  </span>
                  <span className="block text-xs text-ui-muted">Job status: {caption(row.status)}{row.can_archive && ' → archived'}</span>
                  {!row.can_archive && <span className="block text-xs text-ui-ink-amber-400">{row.issues.join(' · ')}</span>}
                </span>
              </label>
              {mode !== 'confirm' && <button className={workspaceButton} onClick={() => { close(); openTimeline(row.job_id); }}>
                Timeline <ArrowUpRight className="inline h-3 w-3" aria-hidden="true" />
              </button>}
            </li>)}</ul>
          {mode !== 'history' && <div className="sticky bottom-0 flex justify-end gap-3 border-t border-ui-line-soft bg-ui-panel py-3">
            {mode === 'confirm' && <button disabled={busy} className={workspaceButton} onClick={() => move('archive')}>Back</button>}
            <button disabled={locked || stale || !chosen.length} className={primary}
              onClick={() => mode === 'confirm' ? void save() : move('confirm')}>
              {mode === 'confirm' ? 'Confirm archive' : 'Preview changes (' + chosen.length + ')'}
            </button>
          </div>}
        </>}
      </div>
    </DashboardWorkspace>
  </>;
}
