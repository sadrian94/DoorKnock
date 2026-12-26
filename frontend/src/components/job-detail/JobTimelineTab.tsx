import React, { useState } from 'react';
import { SubmissionSummary } from '../SubmissionFields';
import { Clock, Trash2 } from 'lucide-react';
import type { Job } from '../../types';
import { useTimeSettings } from '../../timeSettings';
import { formatDate, formatDateTime, hasUnknownTimeZone } from '../../lib/time';

interface JobTimelineTabProps {
  activeJob: Job;
  onJobUpdated: (updated: Job) => void;
}

export const JobTimelineTab: React.FC<JobTimelineTabProps> = ({
  activeJob,
  onJobUpdated,
}) => {
  const { settings } = useTimeSettings();
  const [deleteEventId, setDeleteEventId] = useState<string | null>(null);
  const [timelineBusy, setTimelineBusy] = useState(false);
  const [timelineNotice, setTimelineNotice] = useState('');
  const [timelineError, setTimelineError] = useState('');
  const [undoEventId, setUndoEventId] = useState<string | null>(null);

  async function correctTimeline(eventId: string, restore = false) {
    if (!activeJob.application || timelineBusy) return;
    setTimelineBusy(true);
    setTimelineError('');
    try {
      const base = `/api/pipeline/applications/${encodeURIComponent(activeJob.application.id)}/timeline/${encodeURIComponent(eventId)}`;
      const response = await fetch(restore ? `${base}/restore` : base, { method: restore ? 'POST' : 'DELETE' });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Could not update timeline.');
      setDeleteEventId(null);
      setUndoEventId(restore ? null : eventId);
      setTimelineNotice(result.message);
      const updatedResponse = await fetch(`/api/jobs/${encodeURIComponent(activeJob.id)}`);
      if (!updatedResponse.ok) throw new Error('Change saved. Reopen this job to refresh the timeline.');
      const updated = await updatedResponse.json() as Job;
      onJobUpdated(updated);
    } catch (err) {
      setTimelineError(err instanceof Error ? err.message : 'Could not update timeline.');
    } finally { setTimelineBusy(false); }
  }

  return (
    <div className="space-y-3">
      {timelineNotice && <p role="status" className="text-xs text-ui-body">{timelineNotice} {undoEventId && <button disabled={timelineBusy} onClick={() => void correctTimeline(undoEventId, true)} className="ml-2 text-ui-ink-amber-300 underline disabled:opacity-50">Undo</button>}</p>}
      {timelineError && <p role="alert" className="text-xs text-ui-ink-red-300">{timelineError}</p>}
      {(!activeJob.timeline || activeJob.timeline.length === 0) ? (
        <div className="text-center py-10 border border-dashed border-ui-line-soft rounded-xl">
          <Clock className="h-10 w-10 text-ui-faint mx-auto mb-2" />
          <p className="text-sm text-ui-muted">No timeline events recorded yet.</p>
        </div>
      ) : (
        <div className="relative border-l border-ui-line-soft ml-4 space-y-6">
          {activeJob.timeline.map((event) => (
            <div key={event.id} className="relative pl-6">
              <div className="absolute -left-1.5 top-1.5 h-3 w-3 rounded-full bg-ui-fill-amber-500 border-2 border-ui-line-subtle"></div>
              <div className="flex items-center justify-between text-xs text-ui-muted">
                <span className="font-semibold text-ui-secondary">{event.title}</span>
                <span title={formatDateTime(event.occurred_at, settings.timezone)}>
                  {formatDate(event.occurred_at, settings.timezone)}
                  {hasUnknownTimeZone(event.occurred_at) && ' · time zone not recorded'}
                </span>
              </div>
              <div className="mt-2 flex items-center gap-2 text-xs">
                {deleteEventId === event.id ? <>
                  <span className="text-ui-muted">Delete this event? You can undo it.</span>
                  <button disabled={timelineBusy} onClick={() => void correctTimeline(event.id)} className="text-ui-ink-red-300 hover:text-ui-ink-red-200 disabled:opacity-50">Confirm delete</button>
                  <button disabled={timelineBusy} onClick={() => setDeleteEventId(null)} className="text-ui-muted hover:text-ui-heading">Cancel</button>
                </> : <button disabled={timelineBusy} onClick={() => setDeleteEventId(event.id)} aria-label={`Delete timeline event: ${event.title}`} className="flex items-center gap-1 text-ui-subtle hover:text-ui-ink-red-300 disabled:opacity-50"><Trash2 className="h-3 w-3" />Delete</button>}
              </div>
              <SubmissionSummary event={event} />
              {event.description && (
                <p className="text-xs text-ui-muted mt-1">{event.description}</p>
              )}
            </div>
          ))}
        </div>
      )}
      {!!activeJob.deleted_timeline?.length && <details className="border-t border-ui-line-soft pt-3 text-xs text-ui-subtle">
        <summary className="cursor-pointer">Deleted events ({activeJob.deleted_timeline.length})</summary>
        <div className="mt-3 space-y-2">{activeJob.deleted_timeline.map((event) => <div key={event.id} className="flex items-center justify-between gap-3"><span>{event.title} · {formatDate(event.occurred_at, settings.timezone)}</span><button disabled={timelineBusy} onClick={() => void correctTimeline(event.id, true)} className="text-ui-ink-amber-300 disabled:opacity-50">Restore</button></div>)}</div>
      </details>}
    </div>
  );
};
