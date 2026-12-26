export type DocumentChoice = { version: string; filename: string; sha256: string };
export type DocumentOptions = { resume: DocumentChoice[]; cover_letter: DocumentChoice[] };
export const documentKinds = [['resume', 'Resume'], ['cover_letter', 'Cover letter']] as const;
export type Selections = Record<keyof DocumentOptions, string>;

export function documentRef(doc: DocumentChoice) {
  return `${doc.version}:${doc.sha256}`;
}

// Only emit allowlisted identifiers. Names, URLs and paths never enter shell syntax.
export function applicationCommand(jobId: string, channel: string, selected: Selections, options: DocumentOptions | null, usJob = false) {
  if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}$/.test(jobId) || !['chrome', 'msedge'].includes(channel)) return null;
  const args = ['uv run python -m backend.app.apply', '--job-id', jobId, '--channel', channel];
  if (usJob === true) args.push('--country', 'US');
  for (const [kind] of documentKinds) {
    const ref = selected[kind];
    if (!ref) continue;
    if (!/^v[0-9]{3,}:[a-f0-9]{64}$/.test(ref) || !options?.[kind].some(doc => documentRef(doc) === ref)) return null;
    args.push(kind === 'resume' ? '--resume-ref' : '--cover-letter-ref', ref);
  }
  return args.join(' ');
}
