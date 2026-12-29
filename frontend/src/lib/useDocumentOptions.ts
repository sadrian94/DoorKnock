import { useEffect, useState } from 'react';

export type DocumentKind = 'resume' | 'cover_letter';
export type DocumentChoice = { version: string; filename: string; sha256: string };
export type DocumentOptions = Record<DocumentKind, DocumentChoice[]>;
export const documentKinds: readonly [DocumentKind, string][] = [
  ['resume', 'Resume'],
  ['cover_letter', 'Cover letter'],
];
export const documentRef = (doc: Pick<DocumentChoice, 'version' | 'sha256'>) => `${doc.version}:${doc.sha256}`;

function isChoice(value: DocumentChoice) {
  return value && typeof value.filename === 'string' && typeof value.version === 'string'
    && /^v[0-9]{3,}$/.test(value.version) && typeof value.sha256 === 'string' && /^[a-f0-9]{64}$/.test(value.sha256);
}

export function useDocumentOptions(jobId: string) {
  const [result, setResult] = useState<{ jobId: string; options: DocumentOptions | null } | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/submission-options`, { signal: controller.signal });
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (!documentKinds.every(([kind]) => Array.isArray(data[kind]) && data[kind].every(isChoice))) throw new Error();
        if (!controller.signal.aborted) setResult({ jobId, options: data });
      } catch {
        if (!controller.signal.aborted) setResult({ jobId, options: null });
      }
    }
    void load();
    return () => controller.abort();
  }, [jobId]);
  const current = result?.jobId === jobId ? result : null;
  return { options: current?.options ?? null, failed: current?.options === null };
}
