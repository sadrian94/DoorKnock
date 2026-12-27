import type { NextAction } from '../types';
import { calendarDay } from './time.ts';

const priority: Record<NextAction['kind'], number> = {
  interview: 0, interview_review: 0, assessment: 0, thank_you: 1, record_review: 2,
  followup: 3, status_check: 4, paused: 5, closed: 6,
};

export function partitionActions(items: NextAction[], timezone: string, now = new Date()) {
  const today = calendarDay(now.toISOString(), timezone)!;
  const sorted = items.filter(item => !['paused', 'closed'].includes(item.state)).slice().sort((a, b) =>
    Number(!a.date) - Number(!b.date) || (a.date || '').localeCompare(b.date || '') ||
    priority[a.kind] - priority[b.kind] || a.company.localeCompare(b.company) || a.title.localeCompare(b.title));
  return {
    deadlines: sorted.filter(item => (item.kind === 'interview' || item.kind === 'assessment') &&
      item.due_date && item.date && item.date <= today)
      .sort((a, b) => a.due_date!.localeCompare(b.due_date!)),
    today: sorted.filter(item => !item.date || item.date <= today),
    upcoming: sorted.filter(item => item.date && item.date > today),
    overdue: sorted.filter(item => item.date && item.date < today).length,
  };
}

export function nextInterview(items: NextAction[], timezone: string, now: Date) {
  const today = calendarDay(now.toISOString(), timezone)!;
  return items.flatMap(item => {
    if (item.kind !== 'interview' || !item.due_date) return [];
    const date = calendarDay(item.due_date, timezone);
    const start = item.interview?.starts_at ? Date.parse(item.interview.starts_at) : Infinity;
    if (!date || date < today || !(start >= now.getTime())) return [];
    return [{ item, date, start }];
  }).sort((a, b) => a.date.localeCompare(b.date) || a.start - b.start)[0];
}

export function nextSelection(items: NextAction[], currentId: string): string | null {
  if (items.length < 2) return null;
  const index = items.findIndex(item => item.application_id === currentId);
  return items[(index + 1) % items.length].application_id;
}
