import type { DocumentOptions } from './applicationCommand';

const names = {
  first_name: 'first name', last_name: 'last name', email: 'email', phone: 'phone',
  authorization: 'work authorization', sponsorship: 'future sponsorship',
};
type Gap = keyof typeof names;
export type Readiness = {
  profile: { contact_gaps: Gap[]; us_gaps: Gap[] } | null;
  host: string | null;
  submitted: boolean;
  related_job_ids: string[];
  desktop: boolean;
};

export function isReadiness(data: Readiness) {
  const gaps = (items: unknown) => Array.isArray(items) &&
    items.every(k => typeof k === 'string' && Object.hasOwn(names, k));
  return !!data && typeof data.submitted === 'boolean' && typeof data.desktop === 'boolean'
    && (data.host === null || typeof data.host === 'string')
    && Array.isArray(data.related_job_ids) && data.related_job_ids.every(id => typeof id === 'string')
    && (data.profile === null || (gaps(data.profile?.contact_gaps) && gaps(data.profile?.us_gaps)));
}

export function readinessItems(review: Readiness, usJob: boolean, options: DocumentOptions | null, failed: boolean) {
  const profile = review.profile;
  const gaps = profile ? [...profile.contact_gaps, ...(usJob ? profile.us_gaps : [])] : [];
  const versions = options?.resume.length ?? 0;
  return [
    { title: 'Destination', good: !!review.host, text: review.host
      ? `Verify the role at ${review.host}` : 'Bring the official HTTPS link' },
    { title: 'Answer memory', good: !!profile && !gaps.length, text: !profile
      ? 'Check workspace/profile.yaml before scanning'
      : gaps.length ? 'Review ' + gaps.map(k => names[k]).join(', ')
      : usJob ? 'Contact and US answers available' : 'Contact details available' },
    { title: 'Resume', good: versions > 0, text: failed ? 'Could not verify documents'
      : !options ? 'Checking versions…' : versions ? `${versions} verified version${versions === 1 ? '' : 's'} available`
      : 'Prepare a resume or attach one manually' },
    { title: 'History', good: !!review.host && !review.submitted && !review.related_job_ids.length, text: review.submitted
      ? 'Submission recorded for this job' : review.related_job_ids.length ? 'Possible repeat application'
      : review.host ? 'No recorded submission found' : 'No submission here. Link unavailable for matching.' },
  ];
}
