import { useState } from 'react';
import type { TimelineEvent } from '../types';
import { documentKinds as kinds, documentRef, useDocumentOptions } from '../lib/useDocumentOptions';

export function SubmissionFields({ jobId }: { jobId: string }) {
  const { options, failed } = useDocumentOptions(jobId);
  const [choices, setChoices] = useState<Record<string, string>>({});
  return <fieldset className="space-y-2 rounded-xl border border-ui-line-soft p-3 text-xs text-ui-body">
    <legend className="px-1 font-semibold">Documents actually submitted</legend>
    <p className="text-ui-muted">The latest available versions are preselected. Check them before saving. Leave unknown if unsure. Saving records this job description and match score as they appear now.</p>
    {!options && <p role="status">{failed ? 'Could not verify published files. You can still record the event.' : 'Checking published versions…'}</p>}
    <div className="grid gap-3 sm:grid-cols-2">
      {kinds.map(([kind, label]) => {
        // The API lists verified publications newest first.
        const latest = options?.[kind][0];
        return <label key={kind} className="min-w-0">{label}
          <select name={`submitted_${kind}`}
            value={choices[kind] ?? (latest ? documentRef(latest) : '')}
            onChange={event => setChoices({ ...choices, [kind]: event.target.value })}
            className="mt-1 block w-full rounded border border-ui-line-strong bg-ui-page p-2">
            <option value="">Unknown</option>
            {options?.[kind].map(doc => <option key={doc.version} value={documentRef(doc)}>{doc.version} · {doc.filename}</option>)}
            <option value="external">External or unlisted file</option>
            <option value="none">Not submitted</option>
          </select>
        </label>;
      })}
    </div>
  </fieldset>;
}

export function SubmissionSummary({ event }: { event: TimelineEvent }) {
  if (event.event_type !== 'application_submitted' && !event.submission) return null;
  const snapshot = event.submission;
  if (!snapshot) return <p className="mt-2 text-xs text-ui-muted">Submitted versions unknown</p>;
  const posting = snapshot.posting_at_recording;
  return <div className="mt-3 space-y-1 rounded-xl border border-ui-line-soft p-3 text-xs text-ui-body">
    {kinds.map(([kind, label]) => {
      const doc = snapshot.documents[kind];
      const version = doc?.version;
      return <p key={kind} className="break-words"><strong>{label}</strong> · {version === 'external' ? 'External or unlisted' :
        version === 'none' ? 'Not submitted' : version ? `${version} · ${doc?.filename}` : 'Unknown'}</p>;
    })}
    <details className="pt-1">
      <summary className="cursor-pointer text-ui-muted">Posting when recorded · Match {posting.suitability_score ?? 'unknown'}</summary>
      <p className="my-2 font-medium">{posting.company} · {posting.title}</p>
      <p className="max-h-60 overflow-auto whitespace-pre-wrap break-words">{posting.job_description || 'Description unavailable'}</p>
    </details>
  </div>;
}
