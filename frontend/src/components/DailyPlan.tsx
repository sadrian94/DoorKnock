import { ArrowUpRight } from 'lucide-react';
import type { DashboardSummary, PlanStep } from '../types';
import { formatDate } from '../lib/time';

function context(step: PlanStep, today: string, zone: string) {
  if (step.kind === 'saved') {
    return 'Saved fit ' + step.fit + '/100' + (step.missing.length ? ' · Verify ' + step.missing.join(' and ') : ' · Check availability');
  }
  const day = step.deadline ?? step.date;
  if (!day) return 'Date to confirm';
  const date = day === today ? 'today' : formatDate(day, zone, { month: 'short', day: 'numeric' });
  const time = step.starts_at && new Date(step.starts_at).toLocaleTimeString('en-US', {
    timeZone: zone, hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
  });
  if (step.kind === 'interview') return 'Interview ' + date + (time ? ' · ' + time : ' · Time to confirm');
  if (step.kind === 'assessment') return 'Deadline ' + date;
  return day < today ? 'Review overdue · ' + date : 'Review today';
}

export function DailyPlan({ plan, today, zone, now, open, reviewCount }: {
  plan: NonNullable<DashboardSummary['daily_plan']>; today: string; zone: string; now: Date;
  open: (id: string, tab?: 'timeline') => void; reviewCount: number;
}) {
  return <section aria-labelledby="daily-plan" className="dashboard-surface min-w-0 rounded-2xl border border-ui-line-soft bg-ui-panel/70 p-4 sm:p-5">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h3 id="daily-plan" className="font-semibold text-ui-heading">Today’s plan</h3>
      <p className="text-xs text-ui-muted">Deadlines first · Due actions · Saved fit order</p>
    </div>
    {plan.steps.length ? <ol className="mt-2 divide-y divide-ui-line-soft">
      {plan.steps.map((step, index) => {
        const started = step.kind === 'interview' && step.starts_at && Date.parse(step.starts_at) <= now.getTime();
        return <li key={step.job_id}>
          <button type="button" onClick={() => open(step.job_id, step.kind === 'saved' ? undefined : 'timeline')}
            className="group flex w-full items-center gap-3 rounded-lg py-3 text-left hover:bg-ui-raised sm:px-2">
            <span aria-hidden="true" className="text-sm font-semibold tabular-nums text-ui-ink-amber-400">{String(index + 1).padStart(2, '0')}</span>
            <span className="flex min-w-0 flex-1 flex-col gap-1 break-words text-xs text-ui-muted sm:flex-row sm:items-center sm:justify-between sm:gap-4">
              <span className="min-w-0">
                <span className="block text-sm font-semibold text-ui-heading">{started ? 'Check interview record' : step.action}</span>
                {step.company} · {step.title}
              </span>
              <span className="sm:text-right">{context(step, today, zone)}</span>
            </span>
            <ArrowUpRight aria-hidden="true" className="h-4 w-4 shrink-0 text-ui-muted group-hover:text-ui-ink-amber-400" />
          </button>
        </li>;
      })}
    </ol> : <p className="mt-3 text-sm text-ui-body">No actions due or ranked roles to review today.</p>}
    {!!plan.remaining && <p className="text-xs text-ui-muted">{plan.remaining} more in today’s actions below.</p>}
    {!!reviewCount && <p className="mt-2 text-xs text-ui-muted">Saved roles awaiting review in the shortlist · {reviewCount}</p>}
  </section>;
}
