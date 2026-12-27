import type { ShortlistRole } from '../types';

export interface Preferences {
  enabled: boolean;
  roles: string;
  industries: string;
  locations: string;
  workplace: string;
  minimum: string;
  period: 'hour' | 'year';
  freshDays: string;
}

export const defaults: Preferences = {
  enabled: false, roles: '', industries: '', locations: '', workplace: '', minimum: '', period: 'year', freshDays: '',
};

export function parsePreferences(value: string | null): Preferences {
  try {
    const prefs = JSON.parse(value ?? 'null');
    if (prefs && Object.entries(defaults).every(([key, entry]) => typeof prefs[key] === typeof entry)
        && ['', 'remote', 'hybrid', 'onsite'].includes(prefs.workplace)
        && ['hour', 'year'].includes(prefs.period) && ['', '7', '14', '30'].includes(prefs.freshDays)
        && (!prefs.minimum || (Number.isFinite(+prefs.minimum) && +prefs.minimum > 0))) return prefs;
  } catch { /* Corrupt or unavailable storage leaves the baseline intact. */ }
  return defaults;
}

export function ageDays(value: string | undefined, today: string) {
  if (!value) return null;
  const days = (Date.parse(today) - Date.parse(value)) / 86400000;
  return Number.isInteger(days) && days >= 0 ? days : null;
}

// Keep punctuation in terms such as C++ and avoid matching "IN" inside "Austin".
function matchTerms(terms: string, value?: string | null) {
  const tokens = terms.split(',').map(term => term.trim().toLowerCase()).filter(Boolean);
  if (!tokens.length || !value?.trim()) return null;
  const text = value.toLowerCase();
  return tokens.some(term => {
    let position = text.indexOf(term);
    while (position !== -1) {
      const left = text[position - 1] ?? '';
      const right = text[position + term.length] ?? '';
      if (!/[\p{L}\p{N}]/u.test(left) && !/[\p{L}\p{N}+#]/u.test(right)) return true;
      position = text.indexOf(term, position + 1);
    }
    return false;
  });
}

export function prioritize(roles: ShortlistRole[], prefs: Preferences, today: string) {
  return roles.map((role, index) => {
    const notes: string[] = [];
    const baseline = { role, index, score: role.fit, notes };
    if (!prefs.enabled || role.fit === null || role.issues.length) return baseline;
    const facts = role.facts ?? {};
    const age = ageDays(facts.published_on, today);
    let weighted = role.fit * 35;
    let total = 35;
    function group(weight: number, criteria: [string, string, boolean | null][]) {
      let used = 0, matches = 0;
      for (const [label, selected, result] of criteria) {
        if (!selected.trim()) continue;
        if (result !== null) {
          used++;
          matches += Number(result);
        }
        notes.push(label + (result === null ? ' unknown' : result ? ' matches' : ' outside preference'));
      }
      if (used) {
        total += weight;
        weighted += 100 * weight * matches / used;
      }
    }
    group(20, [
      ['Title', prefs.roles, matchTerms(prefs.roles, role.title)],
      ['Industry', prefs.industries, matchTerms(prefs.industries, facts.industry)],
    ]);
    const mode = role.workplace?.toLowerCase().replace(/[- ]/g, '');
    group(10, [
      ['Location', prefs.locations, matchTerms(prefs.locations, role.location)],
      ['Work mode', prefs.workplace, mode && ['remote', 'hybrid', 'onsite'].includes(mode) ? mode === prefs.workplace : null],
      ['Pay', prefs.minimum, facts.period === prefs.period && facts.minimum_usd != null ? facts.minimum_usd >= +prefs.minimum : null],
    ]);
    group(10, [['Posting age', prefs.freshDays, age === null ? null : age <= +prefs.freshDays]]);
    return { ...baseline, score: weighted / total };
  }).sort((a, b) => prefs.enabled ? (b.score ?? -1) - (a.score ?? -1) || a.index - b.index : a.index - b.index);
}

export type SkillStatus = 'unreviewed' | 'evidence' | 'missing' | 'gap';

export function skillEvidence(statuses: ReadonlyMap<string, SkillStatus>, skill: { key: string; aliases?: string[] }) {
  const keys = [skill.key, ...(skill.aliases ?? []).map(alias => alias.toLowerCase())];
  const values = new Set(keys.flatMap(key => statuses.has(key) ? [statuses.get(key)!] : []));
  const status: SkillStatus = values.size === 1 ? values.values().next().value! : 'unreviewed';
  return { status, conflict: values.size > 1, keys };
}

export function skillNextStep(status: SkillStatus, count: number) {
  if (status === 'gap' && count >= 2) return 'Build a small project using this skill and document a reproducible result.';
  if (status === 'missing') return 'Find a verifiable work sample before making a claim.';
  return '';
}
