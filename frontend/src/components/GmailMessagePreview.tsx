import { useEffect, useState } from 'react';
import { loadMessagePreview } from '../lib/gmailMessagePreview';
import type { GmailMessagePreview as Preview } from '../lib/gmailMessagePreview';

export function GmailMessagePreview({ messageId, connected }: { messageId: string; connected: boolean }) {
  const [attempt, setAttempt] = useState(0);
  const requestKey = `${messageId}:${connected ? 1 : 0}:${attempt}`;
  const [result, setResult] = useState<{ key: string; preview: Preview | null; error: string } | null>(null);

  useEffect(() => {
    if (!connected) return;
    const controller = new AbortController();
    let active = true;
    void loadMessagePreview(messageId, controller.signal).then(value => {
      if (active) setResult({ key: requestKey, preview: value, error: '' });
    }).catch(reason => {
      if (active) {
        setResult({
          key: requestKey,
          preview: null,
          error: reason instanceof Error ? reason.message : 'Could not load email preview. Try again or open the original in Gmail.',
        });
      }
    });
    return () => { active = false; controller.abort(); };
  }, [messageId, connected, requestKey]);

  const current = result?.key === requestKey ? result : null;
  const preview = current?.preview ?? null;
  const error = current?.error ?? '';
  const loading = connected && current === null;

  return <section aria-label="Email preview" aria-busy={loading} className="min-w-0 space-y-3 rounded-lg border border-ui-line-soft bg-ui-page/40 p-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h5 className="text-xs font-medium text-ui-muted">Email preview</h5><span className="text-xs text-ui-muted">Read live · Not saved</span></div>
    {!connected ? <p className="text-sm text-ui-muted">Connect Gmail in Settings to read this email here.</p> : loading ? <p role="status" className="text-sm text-ui-muted">Loading email…</p> : error ? <div className="space-y-2"><p role="alert" className="break-words text-sm text-ui-body">{error}</p><button onClick={() => setAttempt(current => current + 1)} className="text-sm text-ui-ink-amber-400 underline-offset-4 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-ui-ink-amber-500">Retry preview</button></div> : preview && <>
      <p className="break-words text-sm font-semibold text-ui-heading">{preview.subject || '(No subject)'}</p>
      <div tabIndex={0} aria-label="Email content" className="max-h-64 overflow-y-auto whitespace-pre-wrap break-words text-sm leading-relaxed text-ui-body focus-visible:outline focus-visible:outline-2 focus-visible:outline-ui-ink-amber-500">{preview.body || 'No text preview is available. Open the original email in Gmail.'}</div>
      <p className="text-xs text-ui-muted">Text only. For meeting times or changes, check the latest calendar invitation in Gmail.</p>
      {preview.truncated && <p className="text-xs text-ui-muted">Showing the first 20,000 characters. Open the original email in Gmail for the rest.</p>}
    </>}
  </section>;
}
