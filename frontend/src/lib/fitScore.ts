export function fitTone(score?: number | null) {
  if (typeof score !== 'number' || !Number.isFinite(score) || score < 0 || score > 100) return 'unknown';
  return score >= 90 ? 'green' : score >= 75 ? 'amber' : 'red';
}
