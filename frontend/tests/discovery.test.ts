import test from 'node:test';
import assert from 'node:assert/strict';
import { parseListings } from '../src/lib/discovery.ts';

test('paste supports links and spreadsheet rows without losing empty columns', () => {
  assert.deepEqual(parseListings('\n https://example.invalid/a \r\nhttps://example.invalid/b\t\tExample Co\tRemote\r\n'), [
    { job_url: 'https://example.invalid/a', title: '', company: '', location: '' },
    { job_url: 'https://example.invalid/b', title: '', company: 'Example Co', location: 'Remote' },
  ]);
});

test('do not silently truncate pasted rows or accept hidden columns', () => {
  assert.throws(() => parseListings('   '));
  assert.throws(() => parseListings('https://example.invalid/a\tTitle\tCompany\tTown\tPrivate note'));
  assert.throws(() => parseListings('https://example.invalid/a\n'.repeat(51)));
  assert.equal(parseListings('https://example.invalid/a\n'.repeat(50)).length, 50);
});
