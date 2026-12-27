import type { ApplicationAnalyticsRecord, DashboardSummary } from '../types';
import { skillEvidence, type SkillStatus } from './priorities.ts';

// Treat the API's local calendar days as dates, independent of the browser time zone.
function shift(day: string, days: number) {
  const date = new Date(day + 'T00:00:00Z');
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function lastSunday(day: string) {
  return shift(day, -new Date(day + 'T00:00:00Z').getUTCDay());
}

function week(end: string, records: ApplicationAnalyticsRecord[]) {
  const start = shift(end, -6);
  const includes = (day?: string) => !!day && start <= day && day <= end;
  const sent = records.filter(row => includes(row.applied_date));
  return {
    start, end, sent,
    replies: records.filter(row => includes(row.milestones.reply)),
    interviews: records.filter(row => includes(row.milestones.interview)),
    offers: records.filter(row => includes(row.milestones.offer)),
    rejections: records.filter(row => includes(row.milestones.rejection)),
  };
}

function conversion(end: string, records: ApplicationAnalyticsRecord[]) {
  const { start, sent } = week(end, records);
  const jobs = new Map(sent.map(row => [row.job_id, row]));
  const interviews = sent.filter(({ applied_date, milestones }) => milestones.interview
    && milestones.interview >= applied_date && milestones.interview < shift(applied_date, 30));
  return { start, end, jobs, interviews };
}

export function weeklyReview(data: DashboardSummary, statuses: ReadonlyMap<string, SkillStatus>) {
  const { through_date: asOf, records, outcome_window: window } = data.analytics;
  const end = lastSunday(shift(asOf, -1));
  const activity = week(end, records);
  const previous = week(shift(end, -7), records);
  // Even the final submission on Sunday must have 30 completed calendar days.
  const matureEnd = lastSunday(shift(asOf, -30));
  const mature = conversion(matureEnd, records);
  const prior = conversion(shift(matureEnd, -7), records);
  const resumes = (window?.resumes ?? []).flatMap(group => {
    const jobs = group.jobs.filter(job => mature.jobs.has(job.job_id));
    return jobs.length ? [{ ...group, jobs, interviews: jobs.filter(job => job.interview).length }] : [];
  }).sort((a, b) => b.jobs.length - a.jobs.length);

  const demand = data.shortlist?.demand;
  const skills = (demand?.skills ?? []).filter(skill => skill.job_ids.length >= 2)
    .map(skill => ({ ...skill, status: skillEvidence(statuses, skill).status }));
  const related = new Map([...records, ...(data.shortlist?.ranked ?? []), ...(data.shortlist?.review ?? [])]
    .map(role => [role.job_id, role]));
  function focus() {
    const skill = skills.find(s => s.status === 'missing' || s.status === 'gap');
    if (skill && demand) {
      return {
        title: skill.status === 'missing' ? 'Find a work sample for ' + skill.label : 'Practice ' + skill.label + ' in a small project',
        detail: skill.label + ' appears in ' + skill.job_ids.length + ' of ' + demand.covered
          + ' analyzed listings. ' + (skill.status === 'missing'
            ? 'You marked the evidence as missing. Check one job’s requirements against work you can document.'
            : 'You confirmed this gap. Use one listed requirement as the task and record a reproducible result.'),
        job: related.get(skill.job_ids[0]),
      };
    }
    const unknown = resumes.find(group => group.kind === 'unknown');
    if (unknown) {
      return {
        title: 'Record the file used for your next application',
        detail: 'The submitted resume is unknown for ' + unknown.jobs.length + ' of ' + mature.jobs.size
          + ' applications in the latest fully observed week. Confirm the file at submission so future results can be compared.',
        job: mature.jobs.get(unknown.jobs[0].job_id),
      };
    }
    if (mature.jobs.size) {
      const count = mature.interviews.length;
      return {
        title: count ? 'Identify one example worth reusing' : 'Check one application against the job description',
        detail: count + ' of ' + mature.jobs.size + ' applications in the fully observed week reached interview within 30 days. '
          + (count ? 'Find a documented example that also fits your next target. The result alone cannot explain why you were invited.'
            : 'Compare the first required qualification with the evidence in your application. A missing interview record does not establish rejection.'),
        job: mature.interviews[0] ?? mature.jobs.values().next().value,
      };
    }
    const unreviewed = skills.find(s => s.status === 'unreviewed');
    if (unreviewed && demand) {
      return {
        title: 'Review your evidence for ' + unreviewed.label,
        detail: unreviewed.label + ' appears in ' + unreviewed.job_ids.length + ' of ' + demand.covered
          + ' analyzed listings. Check a requirement and mark your evidence in Skill gaps. A listing cannot establish a personal gap.',
        job: related.get(unreviewed.job_ids[0]),
      };
    }
    if (activity.sent.length) {
      return {
        title: 'Check the latest submission record',
        detail: (activity.sent.length === 1 ? 'Last week’s only submission is' : 'Last week’s ' + activity.sent.length + ' submissions are')
          + ' still within 30 days. Check the date and confirmation before comparing outcomes.',
        job: activity.sent[0],
      };
    }
    const saved = data.shortlist?.ranked ?? [];
    return {
      title: saved.length ? 'Verify one saved opening' : 'Check your application history',
      detail: saved.length ? 'No submissions were recorded last week. Check whether the highest-fit role among '
        + saved.length + ' ranked listings is still open before preparing materials.'
        : 'No dated submissions last week or ranked roles to review. Check for missing confirmed submissions before drawing conclusions.',
      job: saved[0],
    };
  }
  return { activity, previous, mature, prior, resumes, skills, demand, related, focus: focus() };
}
