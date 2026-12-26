import test from 'node:test';
import assert from 'node:assert/strict';
import { applicationCommand, documentRef } from '../src/lib/applicationCommand.ts';

const resume = { version: 'v002', filename: 'Sample $(example).pdf', sha256: 'a'.repeat(64) };
const letter = { ...resume, version: 'v001', sha256: 'b'.repeat(64) };
const options = { resume: [resume], cover_letter: [letter] };
const empty = { resume: '', cover_letter: '' };
const command = 'uv run python -m backend.app.apply --job-id demo-123 --channel ';

test('US answer scope requires explicit opt-in and works without files', () => {
  assert.equal(applicationCommand('demo-123', 'chrome', empty, null, true), command + 'chrome --country US');
  assert.equal(applicationCommand('demo-123', 'msedge', empty, options, false), command + 'msedge');
});

test('no attachments by default, even when documents exist or verification fails', () => {
  for (const data of [options, null]) {
    assert.equal(applicationCommand('demo-123', 'chrome', empty, data), command + 'chrome');
  }
});

test('explicit document selections include content digests and omit filenames', () => {
  const args = applicationCommand('demo-123', 'msedge', { resume: documentRef(resume), cover_letter: documentRef(letter) }, options);
  assert.equal(args, command + 'msedge --resume-ref v002:' + 'a'.repeat(64) + ' --cover-letter-ref v001:' + 'b'.repeat(64));
});

test('reject unexpected command arguments and stale or mismatched selections', () => {
  for (const id of ['-flag', 'id;whoami', 'demo\ncommand', 'id $(example)', 'a&b', 'a|b']) {
    assert.equal(applicationCommand(id, 'chrome', empty, options), null);
  }
  assert.equal(applicationCommand('demo', 'chrome --flag', empty, options), null);
  for (const ref of [documentRef(letter), 'v002:' + 'f'.repeat(64), 'v002:x']) {
    assert.equal(applicationCommand('demo', 'chrome', { ...empty, resume: ref }, options), null);
  }
  assert.equal(applicationCommand('demo', 'chrome', { ...empty, resume: documentRef(resume) }, null), null);
});
