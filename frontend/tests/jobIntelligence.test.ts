import test from 'node:test';
import assert from 'node:assert/strict';
import { outcomeRate, roleGuidance } from '../src/lib/jobIntelligence.ts';
import type { ShortlistRole } from '../src/types.ts';

const role: ShortlistRole = { job_id: 'role', title: 'Analyst', company: 'Example', fit: 80, issues: [], missing: [] };

test('first-month rates distinguish no observations from no recorded outcomes', () => {
  assert.equal(outcomeRate(0, 0), '—');
  assert.equal(outcomeRate(0, 2), '0.0%');
  assert.equal(outcomeRate(1, 3), '33.3%');
});

test('shortlist shows every issue and prioritizes checking past submissions', () => {
  const help = roleGuidance({ ...role, issues: ['previous_submission', 'dealbreaker'], missing: ['pay'] });
  assert.equal(help.action, 'Compare submission records');
  assert.deepEqual(help.reasons, ['Link matches a prior application', 'Potential eligibility issue', 'Missing pay']);
  assert.equal(roleGuidance({ ...role, missing: ['location'] }).action, 'Check posting details');
  assert.equal(roleGuidance(role).action, 'Review application readiness');
});
