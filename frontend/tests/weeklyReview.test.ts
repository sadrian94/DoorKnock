import test from 'node:test';
import assert from 'node:assert/strict';
import { weeklyReview } from '../src/lib/weeklyReview.ts';
import type { ApplicationAnalyticsRecord, DashboardSummary } from '../src/types.ts';

function row(id: string, applied_date: string, milestones: ApplicationAnalyticsRecord['milestones'] = {}) {
  return { job_id: id, title: 'Example role', company: 'Example', applied_date, milestones };
}

function dashboard(records: ApplicationAnalyticsRecord[] = [], through_date = '2026-12-26') {
  return {
    analytics: { records, through_date, records_without_valid_applied_date: 0 },
    shortlist: { ranked: [], review: [] },
  } as unknown as DashboardSummary;
}

test('last complete Monday to Sunday stays fixed over year boundaries and excludes an open Sunday', () => {
  const sunday = weeklyReview(dashboard([], '2027-01-03'), new Map());
  assert.equal(sunday.activity.start, '2026-12-21');
  assert.equal(sunday.activity.end, '2026-12-27');
  const monday = weeklyReview(dashboard([], '2027-01-04'), new Map());
  assert.equal(monday.activity.start, '2026-12-28');
  assert.equal(monday.activity.end, '2027-01-03');
  assert.deepEqual(monday.previous, sunday.activity);
  assert.equal(monday.focus.job, undefined);
  assert.equal(monday.mature.jobs.size, 0);
  assert.deepEqual(monday.resumes, []);
});

test('counts the first milestone on its own date even for a much earlier submission', () => {
  const view = weeklyReview(dashboard([
    row('old', '2026-10-01', { reply: '2026-12-14', interview: '2026-12-20', offer: '2026-12-22' }),
    row('prior', '2026-12-13', { rejection: '2026-12-20' }),
    row('recent', '2026-12-14'), row('last', '2026-12-20'), row('current', '2026-12-21'),
  ]), new Map());
  assert.deepEqual(view.activity.sent.map(r => r.job_id), ['recent', 'last']);
  assert.equal(view.activity.replies.length, 1);
  assert.equal(view.activity.interviews.length, 1);
  assert.equal(view.activity.rejections.length, 1);
  assert.equal(view.activity.offers.length, 0);
  assert.equal(view.previous.sent.length, 1);
  assert.equal(view.mature.jobs.size, 0);
  assert.match(view.focus.title, /submission record/);
});

test('Sunday must be mature and day 29 counts while day 30 does not, including a DST change', () => {
  const records = [
    row('a', '2026-11-01', { interview: '2026-11-30' }),
    row('b', '2026-10-26', { interview: '2026-11-25' }),
    row('c', '2026-11-02'), row('d', '2026-10-25'),
  ];
  const report = weeklyReview(dashboard(records, '2026-12-01'), new Map());
  assert.equal(report.mature.start, '2026-10-26');
  assert.equal(report.mature.end, '2026-11-01');
  assert.deepEqual([...report.mature.jobs.keys()], ['a', 'b']);
  assert.deepEqual(report.mature.interviews.map(r => r.job_id), ['a']);
  assert.equal(report.prior.jobs.size, 1);
  assert.equal(weeklyReview(dashboard(records, '2026-11-30'), new Map()).mature.end, '2026-10-25');
});

test('resume results and missing selections use the observed week only', () => {
  const data = dashboard([row('old', '2026-10-01', { interview: '2026-10-10' }),
    row('a', '2026-11-16'), row('b', '2026-11-22')]);
  data.analytics.outcome_window = {
    first_date: '2026-10-01', last_date: '2026-11-22', pending: 0, missing_dates: 0,
    applications: 3, interview: 1, completed: 0, rejection: 0, reply: 0,
    resumes: [
      { kind: 'published', fingerprint: 'example', interviews: 1, jobs: [
        { job_id: 'old', version: 'v001', interview: true }, { job_id: 'a', version: 'v002', interview: false }] },
      { kind: 'unknown', fingerprint: null, interviews: 0, jobs: [{ job_id: 'b', version: null, interview: false }] },
    ],
  };
  const view = weeklyReview(data, new Map());
  assert.equal(view.resumes[0].jobs.length, 1);
  assert.equal(view.resumes[0].interviews, 0);
  assert.equal(view.focus.job?.job_id, 'b');
  assert.match(view.focus.detail, /1 of 2/);
  assert.equal(data.analytics.outcome_window.resumes[0].interviews, 1);
});

test('only recurring and explicitly confirmed gaps get a project suggestion', () => {
  const data = dashboard();
  data.shortlist = {
    ranked: ['x', 'y'].map(job_id => ({ job_id, title: 'Test', company: 'Example', fit: 70, issues: [], missing: [] })),
    review: [], demand: { postings: 4, covered: 3, skills: [
      { key: 'sql', label: 'SQL', job_ids: ['x', 'y'] }, { key: 'r', label: 'R', job_ids: ['x'] },
    ] },
  };
  const initial = weeklyReview(data, new Map([['r', 'gap']]));
  assert.equal(initial.skills.length, 1);
  assert.match(initial.focus.title, /Review your evidence/);
  assert.match(weeklyReview(data, new Map([['sql', 'missing']])).focus.title, /work sample/);
  const confirmed = weeklyReview(data, new Map([['sql', 'gap']]));
  assert.match(confirmed.focus.title, /project/);
  assert.match(confirmed.focus.detail, /2 of 3/);
  assert.equal(confirmed.focus.job?.job_id, 'x');
  assert.match(weeklyReview(data, new Map([['sql', 'evidence']])).focus.title, /Verify one saved/);
});
