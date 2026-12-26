import type { ShortlistRole } from '../types';

const reviewReasons = {
  previous_submission: ['Link matches a prior application', 'Compare submission records'],
  check_history: ['Applied stage without a submission record', 'Check application history'],
  shared_link: ['Link shared by saved roles', 'Compare postings'],
  dealbreaker: ['Potential eligibility issue', 'Verify requirements'],
  high_risk: ['Fit analysis flagged high risk', 'Review the fit analysis'],
  invalid_analysis: ['Unreadable analysis', 'Check the fit analysis'],
  check_link: ['Missing or invalid link', 'Verify the posting link'],
  missing_fit: ['No valid fit score', 'Review job fit'],
};

export function roleGuidance(role: ShortlistRole) {
  const reasons = role.issues.map(issue => reviewReasons[issue][0]);
  if (role.missing.length) reasons.push('Missing ' + role.missing.join(' and '));
  const action = role.issues.length ? reviewReasons[role.issues[0]][1]
    : role.missing.length ? 'Check posting details' : 'Review application readiness';
  return { reasons, action };
}

export function outcomeRate(count: number, total: number) {
  return total ? (100 * count / total).toFixed(1) + '%' : '—';
}
