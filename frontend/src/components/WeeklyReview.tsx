import { useMemo } from 'react';
import { ArrowUpRight } from 'lucide-react';
import type { DashboardSummary } from '../types';
import { outcomeRate } from '../lib/jobIntelligence';
import { weeklyReview } from '../lib/weeklyReview';
import { formatDate } from '../lib/time';
import { DashboardWorkspace } from './DashboardWorkspace';
import { loadStatuses, statuses } from './ShortlistControls';

const activities = [
  ['sent', 'Applications sent'], ['replies', 'First replies'], ['interviews', 'First interviews reached'],
  ['offers', 'First offers'], ['rejections', 'First confirmed rejections'],
] as const;
const names = { unknown: 'Unconfirmed resume', none: 'No resume sent', external: 'External resume' };
const panel = 'min-w-0 rounded-xl border border-ui-line-soft bg-ui-panel p-4';
const heading = 'text-sm font-semibold text-ui-heading';
const day = (value: string) => formatDate(value, 'UTC', { month: 'short', day: 'numeric', year: 'numeric' });
const range = (week: { start: string; end: string }) => day(week.start) + ' – ' + day(week.end);

export function WeeklyReview({ data, onSelectJob, trigger, onClose }: {
  data: DashboardSummary; onSelectJob: (id: string) => void; trigger: HTMLButtonElement; onClose: () => void;
}) {
  const report = useMemo(() => weeklyReview(data, loadStatuses()), [data]);
  function openJob(job: { job_id: string; title: string; company: string }) {
    return <button key={job.job_id} onClick={() => { onClose(); onSelectJob(job.job_id); }}
      className="block w-full break-words rounded-md py-1.5 text-left font-medium text-ui-ink-amber-400 hover:underline">
      {job.company} · {job.title} <ArrowUpRight aria-hidden="true" className="inline-block h-3.5 w-3.5" />
    </button>;
  }
  return <DashboardWorkspace id="weekly-review" title="Weekly review" size="compact" open
      description={range(report.activity) + ' · Last complete week'} onClose={onClose} trigger={trigger}>
      <div className="space-y-4 p-4 text-xs leading-5 text-ui-body sm:p-6">
        <section className="rounded-xl border border-ui-line-amber-500 bg-ui-fill-amber-950/20 p-4">
          <p className="text-xs font-medium text-ui-ink-amber-400">One focus for this week</p>
          <h4 className="mt-1 break-words text-lg font-semibold leading-6 text-ui-heading">{report.focus.title}</h4>
          <p className="mt-1 break-words">{report.focus.detail}</p>
          {report.focus.job && openJob(report.focus.job)}
        </section>
        <div className="grid gap-4 md:grid-cols-2">
          <section className={panel}>
            <h4 className={heading}>Weekly activity</h4>
            <p className="my-1 text-ui-muted">Compared with {range(report.previous)}</p>
            <table className="w-full text-right tabular-nums">
              <thead className="text-ui-muted"><tr><th className="text-left">Milestone</th><th className="pl-2">Last week</th><th className="pl-3">Prior</th></tr></thead>
              <tbody>{activities.map(([key, label]) => <tr key={key} className="border-t border-ui-line-soft">
                <th scope="row" className="py-2 text-left font-normal">{label}</th>
                <td className="font-semibold text-ui-heading">{report.activity[key].length}</td>
                <td className="pl-3">{report.previous[key].length}</td>
              </tr>)}</tbody>
            </table>
            <p className="mt-2 text-ui-muted">First recorded milestones can come from earlier applications. Replies exclude acknowledgements. A scheduled interview counts as reached.</p>
            {report.activity.sent.length > 0 && <details className="mt-2">
              <summary className="cursor-pointer font-medium text-ui-heading">View last week’s submissions</summary>
              {report.activity.sent.map(openJob)}
            </details>}
          </section>
          <section className={panel}>
            <h4 className={heading}>Interview rate within 30 days</h4>
            <p className="my-1 text-ui-muted">Latest two submission weeks with 30 full days observed for every application.</p>
            {[report.mature, report.prior].map(group => <div key={group.start} className="border-b border-ui-line-soft py-2">
              <p>{range(group)}</p>
              <p className="tabular-nums">{group.jobs.size ? <>
                <strong className="mr-2 text-lg text-ui-heading">{outcomeRate(group.interviews.length, group.jobs.size)}</strong>
                {group.interviews.length} of {group.jobs.size} reached interview
              </> : 'No dated submissions'}</p>
            </div>)}
            <p className="mt-3 text-ui-muted">Submission day through day 29. Small samples and different roles can shift rates sharply.</p>
          </section>
        </div>
        {report.resumes.length > 0 && <details className={panel}>
          <summary className={heading + ' cursor-pointer'}>Interview results by submitted resume</summary>
          <p className="mb-2 text-ui-muted">{range(report.mature)} · Interviews reached within 30 days. Only identical submitted files are grouped. A single result cannot establish which resume works best.</p>
          {report.resumes.map(group => <details key={group.jobs[0].job_id} className="border-t border-ui-line-soft">
            <summary className="cursor-pointer py-2">{group.kind === 'published' ? 'File ' + group.fingerprint : names[group.kind]}
              <span className="ml-2 inline-block font-semibold tabular-nums text-ui-heading">{group.interviews} of {group.jobs.length} reached interview</span>
            </summary>
            {group.jobs.map(job => {
              const row = report.mature.jobs.get(job.job_id);
              return row && openJob(row);
            })}
          </details>)}
        </details>}
        {report.demand && <section className={panel}>
          <h4 className={heading}>Skills in saved and applied jobs</h4>
          <p className="mb-2 text-ui-muted">All time · Required skills found for {report.demand.covered} of {report.demand.postings} listings across eligible saved jobs and dated applications, including closed jobs.</p>
          {report.skills.length ? report.skills.slice(0, 5).map(skill => <details key={skill.key} className="border-t border-ui-line-soft">
            <summary className="cursor-pointer break-words py-2"><strong className="text-ui-heading">{skill.label}</strong> · {skill.job_ids.length} listings · {statuses[skill.status]}</summary>
            {skill.job_ids.map(id => {
              const job = report.related.get(id);
              return job && openJob(job);
            })}
          </details>) : <p>No skill appears in two or more analyzed listings.</p>}
        </section>}
        <p className="text-ui-muted">Dashboard data through {day(data.analytics.through_date)}. Excluded {data.analytics.records_without_valid_applied_date} records with missing or invalid submission dates. Unrecorded outcomes remain unknown.</p>
      </div>
    </DashboardWorkspace>;
}
