import { fitTone } from '../lib/fitScore';
import type { JobAnalysisResult } from '../types';

const colors = {
  green: 'bg-ui-fill-emerald-950/80 text-ui-ink-emerald-400 border-ui-line-emerald-700/70',
  amber: 'bg-ui-fill-amber-950/80 text-ui-ink-amber-400 border-ui-line-amber-700/70',
  red: 'bg-ui-fill-rose-950/80 text-ui-ink-rose-400 border-ui-line-rose-800/70',
  unknown: 'bg-ui-raised text-ui-muted border-ui-line',
};

export function FitBand({ band }: { band: string }) {
  const tone = band === '90–100' ? 'green' : band === '75–89' ? 'amber' : band === 'Below 75' ? 'red' : 'unknown';
  return <span className={'inline-block rounded-full border px-2 py-0.5 ' + colors[tone]}>{band}</span>;
}

export function FitScore({ score }: { score?: number | null }) {
  const tone = fitTone(score);
  return <span className={'inline-flex shrink-0 items-center rounded-full border px-2 py-1 text-xs font-semibold tabular-nums ' + colors[tone]}
    title="Job fit out of 100. Green 90+, amber 75 to under 90, red below 75.">
    {tone === 'unknown' ? 'Not scored' : 'Fit ' + score + '/100'}
  </span>;
}

export function FitBreakdown({ analysis }: { analysis: JobAnalysisResult }) {
  const parts = [
    ['Technical fit', analysis.technical_fit_score],
    ['Domain fit', analysis.domain_fit_score],
    ['Work eligibility', analysis.eligibility_fit_score],
  ] as const;
  if (parts.every(([, value]) => fitTone(value) === 'unknown')) return null;
  return <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
    {parts.map(([name, score]) => <div key={name} className="rounded-lg border border-ui-line-soft bg-ui-page/60 p-3 text-center">
      <dt className="mb-1 text-xs text-ui-muted">{name}</dt>
      <dd><FitScore score={score} /></dd>
    </div>)}
  </dl>;
}
