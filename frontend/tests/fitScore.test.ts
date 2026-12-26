import test from 'node:test';
import assert from 'node:assert/strict';
import { fitTone } from '../src/lib/fitScore.ts';

test('fit colors use numeric cutoffs, including zero and fractional scores', () => {
  assert.deepEqual([0, 74.9, 75, 89.9, 90, 100].map(fitTone),
    ['red', 'red', 'amber', 'amber', 'green', 'green']);
  for (const score of [undefined, null, -1, 101, NaN]) assert.equal(fitTone(score), 'unknown');
});
