import test from 'node:test';
import assert from 'node:assert/strict';
import { isReadiness, readinessItems, type Readiness } from '../src/lib/applicationReadiness.ts';

const review: Readiness = {
  host: 'example.invalid', desktop: true, submitted: false, related_job_ids: [],
  profile: { contact_gaps: [], us_gaps: ['sponsorship'] },
};
const options = { resume: [{ version: 'v001', filename: 'test.pdf', sha256: 'a'.repeat(64) }], cover_letter: [] };

test('US gaps appear only after confirmation and optional cover letters do not block review', () => {
  assert.equal(isReadiness(review), true);
  assert.ok(readinessItems(review, false, options, false).every(item => item.good));
  const gaps = readinessItems(review, true, options, false).filter(item => !item.good);
  assert.deepEqual(gaps.map(item => item.text), ['Review future sponsorship']);
});

test('incomplete checks and possible repeats are distinct from confirmed history', () => {
  const partial = { ...review, host: null, profile: null, related_job_ids: ['other'] };
  const checks = readinessItems(partial, false, null, true);
  assert.ok(checks.every(item => !item.good));
  assert.match(checks[3].text, /Possible repeat/);
  assert.match(readinessItems({ ...partial, submitted: true }, true, null, false)[3].text, /Submission recorded/);
  assert.equal(isReadiness({ ...review, related_job_ids: null } as unknown as Readiness), false);
  assert.equal(isReadiness({ ...review, profile: { contact_gaps: ['other'], us_gaps: [] } } as unknown as Readiness), false);
});
