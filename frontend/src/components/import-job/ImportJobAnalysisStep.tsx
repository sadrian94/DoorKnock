import React from 'react';
import {
  Building2,
  Check,
  CheckCircle2,
  DollarSign,
  Edit3,
  MapPin,
  ShieldAlert,
} from 'lucide-react';
import type { JobAnalysisResult } from '../../types';
import type { EditedJobMeta } from './types';

interface ImportJobAnalysisStepProps {
  analysis: JobAnalysisResult;
  isEditingMeta: boolean;
  editedMeta: EditedJobMeta;
  onToggleEditMeta: () => void;
  onChangeEditedMeta: (next: EditedJobMeta) => void;
}

export const ImportJobAnalysisStep: React.FC<ImportJobAnalysisStepProps> = ({
  analysis,
  isEditingMeta,
  editedMeta,
  onToggleEditMeta,
  onChangeEditedMeta,
}) => {
  const score = analysis.suitability_score ? Math.round(analysis.suitability_score) : null;
  const detectedDealbreakers = (analysis.triage?.dealbreakers_detected || []).filter(
    (d) => d && d.trim().toLowerCase() !== 'none' && d.trim().toLowerCase() !== 'none detected'
  );
  const hasDealbreakers = detectedDealbreakers.length > 0;

  return (
    <div className="p-6 overflow-y-auto flex-1 space-y-5">
      {/* Header Card with Editable Metadata */}
      <div className="bg-ui-page p-4 rounded-xl border border-ui-line-soft flex flex-col gap-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            {!isEditingMeta ? (
              <div>
                <div className="flex flex-wrap items-center gap-2 text-xs text-ui-muted mb-1">
                  <Building2 className="h-3.5 w-3.5 text-ui-ink-amber-500" />
                  <span className="font-semibold text-ui-secondary">{editedMeta.company || analysis.company}</span>
                  {(editedMeta.location || analysis.location) && (
                    <span className="flex items-center gap-1">
                      • <MapPin className="h-3 w-3" /> {editedMeta.location || analysis.location}
                    </span>
                  )}
                  {editedMeta.workplace_type && (
                    <span className="capitalize px-1.5 py-0.5 bg-ui-raised rounded text-[0.6875rem]">
                      {editedMeta.workplace_type}
                    </span>
                  )}
                </div>

                <h3 className="text-lg font-bold text-ui-heading">{editedMeta.title || analysis.title}</h3>

                {(editedMeta.salary_min || analysis.salary_min) && (
                  <p className="text-xs text-ui-ink-amber-400 font-medium mt-1 flex items-center gap-1">
                    <DollarSign className="h-3 w-3" />
                    ${Number(editedMeta.salary_min || analysis.salary_min).toLocaleString()}
                    {(editedMeta.salary_max || analysis.salary_max)
                      ? ` - $${Number(editedMeta.salary_max || analysis.salary_max).toLocaleString()}`
                      : ''}
                    /{editedMeta.salary_interval || analysis.salary_interval || 'yr'}
                  </p>
                )}
              </div>
            ) : (
              /* Inline Metadata Edit Form */
              <div className="space-y-3 bg-ui-panel/90 p-3.5 rounded-xl border border-ui-line">
                <div className="text-xs font-bold text-ui-ink-amber-400 flex items-center gap-1.5 mb-1">
                  <Edit3 className="h-3.5 w-3.5" />
                  <span>Edit Extracted Job Metadata</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label className="text-[0.6875rem] text-ui-muted block mb-1">Job Title</label>
                    <input
                      type="text"
                      value={editedMeta.title}
                      onChange={(e) => onChangeEditedMeta({ ...editedMeta, title: e.target.value })}
                      className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                    />
                  </div>
                  <div>
                    <label className="text-[0.6875rem] text-ui-muted block mb-1">Company</label>
                    <input
                      type="text"
                      value={editedMeta.company}
                      onChange={(e) => onChangeEditedMeta({ ...editedMeta, company: e.target.value })}
                      className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                    />
                  </div>
                  <div>
                    <label className="text-[0.6875rem] text-ui-muted block mb-1">Location</label>
                    <input
                      type="text"
                      value={editedMeta.location}
                      onChange={(e) => onChangeEditedMeta({ ...editedMeta, location: e.target.value })}
                      className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                    />
                  </div>
                  <div>
                    <label className="text-[0.6875rem] text-ui-muted block mb-1">Workplace</label>
                    <select
                      value={editedMeta.workplace_type}
                      onChange={(e) => onChangeEditedMeta({ ...editedMeta, workplace_type: e.target.value })}
                      className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                    >
                      <option value="">Not specified</option>
                      <option value="onsite">Onsite</option>
                      <option value="hybrid">Hybrid</option>
                      <option value="remote">Remote</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-[0.6875rem] text-ui-muted block mb-1">Min Salary ($)</label>
                    <input
                      type="number"
                      value={editedMeta.salary_min}
                      onChange={(e) => onChangeEditedMeta({ ...editedMeta, salary_min: e.target.value })}
                      className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                    />
                  </div>
                  <div>
                    <label className="text-[0.6875rem] text-ui-muted block mb-1">Max Salary ($)</label>
                    <input
                      type="number"
                      value={editedMeta.salary_max}
                      onChange={(e) => onChangeEditedMeta({ ...editedMeta, salary_max: e.target.value })}
                      className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                    />
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-col items-end gap-2 shrink-0">
            <button
              type="button"
              onClick={onToggleEditMeta}
              className="flex items-center gap-1 px-2.5 py-1 text-xs rounded-lg border border-ui-line bg-ui-panel text-ui-body hover:text-ui-ink-amber-300 hover:border-ui-line-amber-500/50 transition cursor-pointer"
              title={isEditingMeta ? 'Done editing metadata' : 'Edit extracted metadata'}
            >
              {isEditingMeta ? (
                <>
                  <Check className="h-3 w-3 text-ui-ink-emerald-400" />
                  <span>Done</span>
                </>
              ) : (
                <>
                  <Edit3 className="h-3 w-3 text-ui-muted" />
                  <span>Edit Details</span>
                </>
              )}
            </button>

            {analysis.triage ? (
              <div className={`px-3 py-1.5 rounded-xl border text-center ${
                analysis.triage.decision === 'STRONG_KNOCK'
                  ? 'bg-ui-fill-emerald-950/60 border-ui-line-emerald-700 text-ui-ink-emerald-400'
                  : analysis.triage.decision === 'SELECTIVE_APPLY'
                  ? 'bg-ui-fill-blue-950/60 border-ui-line-blue-700 text-ui-ink-blue-400'
                  : analysis.triage.decision === 'HARD_PASS'
                  ? 'bg-ui-fill-red-950/60 border-ui-line-red-700 text-ui-ink-red-400'
                  : 'bg-ui-fill-amber-950/60 border-ui-line-amber-700 text-ui-ink-amber-400'
              }`}>
                <span className="block text-xs font-black uppercase tracking-wider">{analysis.triage.decision.replace('_', ' ')}</span>
                <span className="text-[0.625rem] text-ui-muted">Triage Recommendation</span>
              </div>
            ) : score !== null && (
              <div className={`px-4 py-2 rounded-xl border text-center ${
                score >= 85
                  ? 'bg-ui-fill-emerald-950/60 border-ui-line-emerald-700 text-ui-ink-emerald-400'
                  : score >= 70
                  ? 'bg-ui-fill-amber-950/60 border-ui-line-amber-700 text-ui-ink-amber-400'
                  : 'bg-ui-raised border-ui-line text-ui-body'
              }`}>
                <span className="block text-2xl font-black">{score}%</span>
                <span className="text-[0.625rem] font-semibold uppercase tracking-wider">Overall Fit</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* V2 Tactical Brief Presentation */}
      {analysis.triage ? (
        <div className="space-y-3">
          {/* Strategic Thesis & Dealbreaker Audit */}
          <div className="bg-ui-page/80 p-3.5 rounded-xl border border-ui-line-soft space-y-2">
            <div className="text-xs text-ui-secondary leading-relaxed">
              <span className="text-ui-ink-amber-400 font-semibold">Strategic Rationale: </span>
              {analysis.triage.strategic_thesis}
            </div>
            <div className="text-[0.6875rem] text-ui-muted pt-1.5 border-t border-ui-line-soft flex items-center justify-between">
              <span>Dealbreaker Audit:</span>
              {hasDealbreakers ? (
                <span className="text-ui-ink-rose-400 font-semibold flex items-center gap-1">
                  <span>⚠️</span>
                  <span>{detectedDealbreakers.join(', ')}</span>
                </span>
              ) : (
                <span className="text-ui-ink-emerald-400 font-medium">✓ None detected</span>
              )}
            </div>
          </div>

          {/* Acute Friction & Value Hook */}
          {analysis.employer_mandate && (
            <div className="bg-ui-page/80 p-3.5 rounded-xl border border-ui-line-soft space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[0.6875rem] font-bold text-ui-ink-amber-400 uppercase tracking-wider">Acute Employer Bottlenecks</span>
                {analysis.employer_mandate.role_archetype && (
                  <span className="text-[0.625rem] font-bold px-2 py-0.5 rounded bg-ui-fill-blue-500/20 text-ui-ink-blue-300 border border-ui-line-blue-500/30">
                    Role: {analysis.employer_mandate.role_archetype}
                  </span>
                )}
              </div>
              {analysis.employer_mandate.acute_operational_frictions?.length > 0 && (
                <ul className="space-y-1">
                  {analysis.employer_mandate.acute_operational_frictions.map((f, i) => (
                    <li key={i} className="text-xs text-ui-body bg-ui-panel/80 p-2 rounded-lg border border-ui-line-soft/80 flex items-start gap-2">
                      <span className="text-ui-ink-amber-500">🔥</span>
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              )}
              {analysis.employer_mandate.immediate_value_hook && (
                <div className="text-xs text-ui-body bg-ui-fill-amber-950/20 p-2.5 rounded-lg border border-ui-line-amber-900/30">
                  <span className="text-ui-ink-amber-300 font-bold">Day-1 Antidote: </span>
                  {analysis.employer_mandate.immediate_value_hook}
                </div>
              )}
            </div>
          )}

          {/* Gaps & Strategic Defense */}
          {analysis.gaps_and_mitigation && analysis.gaps_and_mitigation.length > 0 && (
            <div className="bg-ui-page/80 p-3.5 rounded-xl border border-ui-line-soft space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[0.6875rem] font-bold text-ui-muted uppercase tracking-wider">Gaps & Strategic Defense</span>
                <span className="text-[0.625rem] font-bold px-2 py-0.5 rounded bg-ui-fill-amber-500/10 text-ui-ink-amber-300 border border-ui-line-amber-500/30">
                  Risk Audit
                </span>
              </div>
              <div className="space-y-1.5">
                {analysis.gaps_and_mitigation.map((g, i) => (
                  <div key={i} className="bg-ui-panel/80 p-2.5 rounded-lg border border-ui-line-soft text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-ui-ink-amber-400 flex items-center gap-1">
                        <span>▲ Gap:</span> <span>{g.gap}</span>
                      </span>
                      <span className="text-[0.625rem] px-1.5 py-0.5 rounded bg-ui-page text-ui-muted border border-ui-line-soft">{g.severity}</span>
                    </div>
                    <div className="text-ui-body text-[0.6875rem] bg-ui-page/60 p-2 rounded border border-ui-line-soft/80 leading-relaxed">
                      <span className="text-ui-ink-emerald-400 font-semibold">🛡️ Defense: </span>
                      {g.compensating_evidence}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Legacy Fallback Presentation */
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3">
            <div className="bg-ui-page/80 p-3 rounded-xl border border-ui-line-soft text-center">
              <span className="text-[0.6875rem] text-ui-muted block mb-1">Technical Stack</span>
              <span className="text-sm font-bold text-ui-ink-amber-400">{analysis.technical_fit_score || score || 85}%</span>
            </div>
            <div className="bg-ui-page/80 p-3 rounded-xl border border-ui-line-soft text-center">
              <span className="text-[0.6875rem] text-ui-muted block mb-1">Domain & Scope</span>
              <span className="text-sm font-bold text-ui-ink-amber-400">{analysis.domain_fit_score || score || 90}%</span>
            </div>
            <div className="bg-ui-page/80 p-3 rounded-xl border border-ui-line-soft text-center">
              <span className="text-[0.6875rem] text-ui-muted block mb-1">Work Eligibility</span>
              <span className="text-sm font-bold text-ui-ink-emerald-400">{analysis.eligibility_fit_score || 100}%</span>
            </div>
          </div>

          {analysis.suitability_reason && (
            <div className="bg-ui-page/60 p-3.5 rounded-xl border border-ui-line-soft">
              <span className="text-xs font-bold text-ui-ink-amber-400 block mb-1">Fit Verdict & Trade-offs:</span>
              <p className="text-xs text-ui-body leading-relaxed">{analysis.suitability_reason}</p>
            </div>
          )}

          {analysis.employer_pain_points && analysis.employer_pain_points.length > 0 && (
            <div className="space-y-1.5">
              <span className="text-xs font-bold text-ui-ink-red-400 uppercase tracking-wider flex items-center gap-1">
                <ShieldAlert className="h-3.5 w-3.5" />
                Target Employer Pain Points (Outreach Hooks)
              </span>
              <ul className="space-y-1">
                {analysis.employer_pain_points.map((pp, i) => (
                  <li key={i} className="text-xs text-ui-body bg-ui-page/80 p-2 rounded-lg border border-ui-line-soft/80 flex items-start gap-2">
                    <span className="text-ui-ink-amber-500 font-bold">•</span>
                    <span>{pp}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {analysis.key_strengths && analysis.key_strengths.length > 0 && (
            <div className="space-y-1.5">
              <span className="text-xs font-bold text-ui-ink-emerald-400 uppercase tracking-wider flex items-center gap-1">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Matched Candidate Evidence
              </span>
              <ul className="space-y-1">
                {analysis.key_strengths.map((str, i) => (
                  <li key={i} className="text-xs text-ui-body bg-ui-page/80 p-2 rounded-lg border border-ui-line-soft/80 flex items-start gap-2">
                    <span className="text-ui-ink-emerald-500 font-bold">✓</span>
                    <span>{str}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
