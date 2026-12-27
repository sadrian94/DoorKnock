import test from 'node:test';
import assert from 'node:assert/strict';
import { ageDays, defaults, parsePreferences, prioritize, skillEvidence, skillNextStep } from '../src/lib/priorities.ts';
import type { ShortlistRole } from '../src/types.ts';

const first: ShortlistRole = { job_id: 'a', title: 'Operations', company: 'Example', fit: 90, issues: [], missing: [] };
const second: ShortlistRole = { ...first, job_id: 'b', title: 'Data Analyst', fit: 80, location: 'Austin, TX', workplace: 'Remote' };
const today = '2026-05-01';

test('synonymous skills reuse existing evidence only when browser notes agree', () => {
  const excel = { key: 'microsoft excel', aliases: ['Excel', 'MS Excel'] };
  assert.equal(skillEvidence(new Map([['excel', 'evidence']]), excel).status, 'evidence');
  const conflict = skillEvidence(new Map([['ms excel', 'gap'], ['microsoft excel', 'evidence']]), excel);
  assert.equal(conflict.status, 'unreviewed');
  assert.ok(conflict.conflict);
  assert.equal(skillEvidence(new Map([['advanced excel', 'gap']]), excel).status, 'unreviewed');
});
const enabled = { ...defaults, enabled: true };

test('saved preferences are opt-in and broken browser state falls back to fit', () => {
  const prefs = { ...defaults, roles: 'analyst' };
  assert.deepEqual(parsePreferences(JSON.stringify(prefs)), prefs);
  for (const bad of ['{', 'null', '{"enabled":true}', JSON.stringify({ ...prefs, minimum: 'Infinity' })])
    assert.deepEqual(parsePreferences(bad), defaults);
  assert.deepEqual(prioritize([first, second], prefs, today).map(r => r.score), [90, 80]);
});

test('personalized order retains fit rank, known groups only and stable ties', () => {
  const roles = [first, second];
  const ordered = prioritize(roles, { ...enabled, roles: 'engineer, ANALYST', industries: 'design' }, today);
  assert.equal(ordered[0].index, 1);
  assert.equal(ordered[0].score, (80 * 35 + 2000) / 55);
  assert.deepEqual(ordered[0].notes, ['Title matches', 'Industry unknown']);
  assert.equal(roles[0], first);
  assert.equal(prioritize([second, { ...first, fit: 80 }], enabled, today)[0].role, second);
});

test('missing dates, pay in a different period and unverified pay never penalize a role', () => {
  const prefs = { ...enabled, minimum: '30', period: 'hour' as const, freshDays: '7' };
  const role = { ...second, imported_on: today, facts: { verified_open_on: today, period: 'year' as const, minimum_usd: 1 } };
  assert.equal(prioritize([role], prefs, today)[0].score, 80);
  assert.equal(prioritize([first], prefs, today)[0].score, 90);
  assert.equal(ageDays('2026-04-24', today), 7);
  assert.equal(ageDays('2026-05-02', today), null);
  const fresh = { ...role, facts: { published_on: '2026-04-24', period: 'hour' as const, minimum_usd: 30 } };
  assert.equal(prioritize([fresh], prefs, today)[0].score, (80 * 35 + 2000) / 55);
});

test('workplace, industry and location use separate signals and whole terms', () => {
  const prefs = { ...enabled, workplace: 'remote', industries: 'design', locations: 'IN' };
  const role = { ...second, facts: { industry: 'Product Design' } };
  const result = prioritize([role], prefs, today)[0];
  assert.deepEqual(result.notes, ['Industry matches', 'Location outside preference', 'Work mode matches']);
  assert.equal(result.score, (80 * 35 + 2000 + 500) / 65);
});

test('project suggestions require both recurrence and a user-confirmed gap', () => {
  assert.equal(skillNextStep('gap', 1), '');
  assert.equal(skillNextStep('unreviewed', 3), '');
  assert.match(skillNextStep('missing', 3), /sample/);
  assert.match(skillNextStep('gap', 2), /project/);
});
