import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
} from 'lucide-react';
import type { Job, JobAnalysisResult } from '../../types';

interface JobJdTabProps {
  activeJob: Job;
  parsedAnalysis: JobAnalysisResult | null;
  isRematching: boolean;
  onRematch: () => void;
}

export const JobJdTab: React.FC<JobJdTabProps> = ({
  activeJob,
  parsedAnalysis,
  isRematching,
  onRematch,
}) => {
  const canAnalyze = [activeJob.job_description, activeJob.job_brief].some(text => (text || '').trim().length >= 30);
  const hasAnalysis = !!(activeJob.suitability_reason || parsedAnalysis);
  return (
    <div className="space-y-6">
        <div className="bg-ui-fill-amber-950/20 border border-ui-line-amber-800/40 rounded-xl p-5 space-y-4 shadow-lg">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ui-line-amber-900/40 pb-3">
            <h4 className="text-xs font-bold text-ui-ink-amber-400 uppercase tracking-wider flex items-center gap-1.5">
              <Sparkles className="h-4 w-4" />
              Tactical Match Brief
            </h4>
            <div className="flex items-center gap-2">
              <button
                onClick={onRematch}
                disabled={isRematching || !canAnalyze}
                className="flex items-center gap-1.5 px-2.5 py-1 text-xs bg-ui-panel hover:bg-ui-raised text-ui-ink-amber-300 font-medium rounded-lg transition border border-ui-line-amber-800/40 disabled:opacity-50 cursor-pointer shadow-sm"
                title="Re-run Match Analysis with V2 Tactical Brief"
              >
                <RefreshCw className={`h-3 w-3 ${isRematching ? 'animate-spin text-ui-ink-amber-400' : ''}`} />
                <span>{isRematching ? 'Analyzing…' : hasAnalysis ? 'Rematch Analysis' : 'Analyze Match'}</span>
              </button>
              {parsedAnalysis?.triage ? (
                <span className={`text-xs font-bold px-2.5 py-1 rounded-full border flex items-center gap-1.5 ${
                  parsedAnalysis.triage.decision === 'STRONG_KNOCK'
                    ? 'bg-ui-fill-emerald-950/80 text-ui-ink-emerald-400 border-ui-line-emerald-700/70'
                    : parsedAnalysis.triage.decision === 'SELECTIVE_APPLY'
                    ? 'bg-ui-fill-amber-950/80 text-ui-ink-amber-400 border-ui-line-amber-700/70'
                    : parsedAnalysis.triage.decision === 'HIGH_RISK_LOW_ROI'
                    ? 'bg-ui-fill-rose-950/80 text-ui-ink-rose-400 border-ui-line-rose-800/70'
                    : 'bg-ui-panel text-ui-muted border-ui-line'
                }`}>
                  <span>{parsedAnalysis.triage.decision === 'STRONG_KNOCK' ? '🎯' : parsedAnalysis.triage.decision === 'SELECTIVE_APPLY' ? '⚡' : parsedAnalysis.triage.decision === 'HIGH_RISK_LOW_ROI' ? '⚠️' : '⛔'}</span>
                  <span>{parsedAnalysis.triage.decision.replace(/_/g, ' ')}</span>
                </span>
              ) : activeJob.suitability_score !== undefined && activeJob.suitability_score !== null && (
                <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-ui-panel text-ui-body border border-ui-line flex items-center gap-1.5">
                  <span>{activeJob.suitability_score >= 90 ? '🎯' : activeJob.suitability_score >= 75 ? '⚡' : '⚠️'}</span>
                  <span>{activeJob.suitability_score >= 90 ? 'STRONG KNOCK' : activeJob.suitability_score >= 75 ? 'SELECTIVE APPLY' : 'HIGH RISK'}</span>
                </span>
              )}
            </div>
          </div>

          <p className="text-xs text-ui-muted">{canAnalyze
            ? 'Analysis sends the job description or brief and your full master evidence record to your configured AI provider.'
            : 'Analysis needs a job description or brief of at least 30 characters.'}</p>
          {parsedAnalysis?.triage ? (
            <div className="space-y-3.5">
              {/* Card 1: Strategic Rationale & Dealbreaker Audit */}
              <div className="bg-ui-page/70 p-3.5 rounded-xl border border-ui-line-soft/80 space-y-2">
                <div className="text-xs text-ui-secondary leading-relaxed font-sans">
                  <span className="font-bold text-ui-ink-amber-400">Strategic Rationale: </span>
                  {parsedAnalysis.triage.strategic_thesis}
                </div>
                <div className="text-[0.6875rem] text-ui-muted pt-1.5 border-t border-ui-line-soft/80 flex items-center justify-between">
                  <span>Dealbreaker Audit:</span>
                  {(() => {
                    const detected = (parsedAnalysis.triage.dealbreakers_detected || []).filter(
                      (d) => d && d.trim().toLowerCase() !== 'none' && d.trim().toLowerCase() !== 'none detected'
                    );
                    if (detected.length > 0) {
                      return (
                        <span className="text-ui-ink-rose-400 font-semibold flex items-center gap-1">
                          <span>⚠️</span>
                          <span>{detected.join(', ')}</span>
                        </span>
                      );
                    }
                    return <span className="text-ui-ink-emerald-400 font-medium">✓ None detected</span>;
                  })()}
                </div>
              </div>

              {/* Card 2: Acute Employer Bottlenecks & Day-1 Antidote */}
              {parsedAnalysis.employer_mandate && (
                <div className="bg-ui-page/70 p-3.5 rounded-xl border border-ui-line-soft/80 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[0.6875rem] font-bold text-ui-ink-amber-400 uppercase tracking-wider flex items-center gap-1.5">
                      <Target className="h-3.5 w-3.5 text-ui-ink-amber-500" />
                      Acute Employer Bottlenecks
                    </span>
                    {parsedAnalysis.employer_mandate.role_archetype && (
                      <span className="text-[0.625rem] font-bold px-2 py-0.5 rounded bg-ui-fill-blue-500/20 text-ui-ink-blue-300 border border-ui-line-blue-500/30">
                        Role: {parsedAnalysis.employer_mandate.role_archetype}
                      </span>
                    )}
                  </div>
                  {parsedAnalysis.employer_mandate.acute_operational_frictions?.length > 0 && (
                    <ul className="space-y-1.5">
                      {parsedAnalysis.employer_mandate.acute_operational_frictions.map((pt, i) => (
                        <li key={i} className="text-xs text-ui-body flex items-start gap-2 bg-ui-panel/60 p-2 rounded-md border border-ui-line-soft">
                          <span className="text-ui-ink-amber-500 font-bold">🔥</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {parsedAnalysis.employer_mandate.immediate_value_hook && (
                    <div className="text-xs text-ui-body bg-ui-fill-amber-950/20 p-2.5 rounded-lg border border-ui-line-amber-900/30">
                      <span className="text-ui-ink-amber-300 font-bold">Day-1 Antidote: </span>
                      {parsedAnalysis.employer_mandate.immediate_value_hook}
                    </div>
                  )}
                </div>
              )}

              {/* Card 3: Gaps & Strategic Defense */}
              {parsedAnalysis.gaps_and_mitigation && parsedAnalysis.gaps_and_mitigation.length > 0 && (
                <div className="bg-ui-page/70 p-3.5 rounded-xl border border-ui-line-soft/80 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[0.6875rem] font-bold text-ui-muted uppercase tracking-wider flex items-center gap-1.5">
                      <ShieldAlert className="h-3.5 w-3.5 text-ui-ink-amber-500" />
                      Identified Gaps & Strategic Defense
                    </span>
                    <span className="text-[0.625rem] font-bold px-2 py-0.5 rounded bg-ui-fill-amber-500/10 text-ui-ink-amber-300 border border-ui-line-amber-500/30">
                      Risk Audit
                    </span>
                  </div>
                  <div className="space-y-1.5">
                    {parsedAnalysis.gaps_and_mitigation.map((g, i) => (
                      <div key={i} className="bg-ui-panel/60 p-2.5 rounded-lg border border-ui-line-soft text-xs space-y-1">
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
            /* Legacy 3-Dimensional & Checklist View */
            <div className="space-y-4">
              {parsedAnalysis && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="bg-ui-page/60 p-3 rounded-lg border border-ui-line-soft text-center">
                    <div className="text-[0.6875rem] text-ui-muted uppercase font-medium">Technical Fit</div>
                    <div className="text-lg font-bold text-ui-ink-emerald-400 mt-0.5">
                      {parsedAnalysis.technical_fit_score ? `${Math.round(parsedAnalysis.technical_fit_score)}%` : 'N/A'}
                    </div>
                  </div>
                  <div className="bg-ui-page/60 p-3 rounded-lg border border-ui-line-soft text-center">
                    <div className="text-[0.6875rem] text-ui-muted uppercase font-medium">Domain Fit</div>
                    <div className="text-lg font-bold text-ui-ink-blue-400 mt-0.5">
                      {parsedAnalysis.domain_fit_score ? `${Math.round(parsedAnalysis.domain_fit_score)}%` : 'N/A'}
                    </div>
                  </div>
                  <div className="bg-ui-page/60 p-3 rounded-lg border border-ui-line-soft text-center">
                    <div className="text-[0.6875rem] text-ui-muted uppercase font-medium">Work Auth / Eligibility</div>
                    <div className="text-lg font-bold text-ui-ink-amber-400 mt-0.5">
                      {parsedAnalysis.eligibility_fit_score ? `${Math.round(parsedAnalysis.eligibility_fit_score)}%` : 'N/A'}
                    </div>
                  </div>
                </div>
              )}

              {(activeJob.suitability_reason || parsedAnalysis?.suitability_reason) && (
                <div>
                  <p className="text-xs text-ui-body leading-relaxed font-sans">
                    {activeJob.suitability_reason || parsedAnalysis?.suitability_reason}
                  </p>
                </div>
              )}

              {parsedAnalysis?.employer_pain_points && parsedAnalysis.employer_pain_points.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-ui-line-amber-900/30">
                  <div className="text-[0.6875rem] font-bold text-ui-ink-amber-400 uppercase tracking-wider flex items-center gap-1.5">
                    <Target className="h-3.5 w-3.5 text-ui-ink-amber-500" />
                    Target Employer Pain Points (DoorKnock Hooks)
                  </div>
                  <ul className="space-y-1.5">
                    {parsedAnalysis.employer_pain_points.map((pt, i) => (
                      <li key={i} className="text-xs text-ui-body flex items-start gap-2 bg-ui-page/40 p-2 rounded-md border border-ui-line-amber-950/50">
                        <span className="text-ui-ink-amber-500 font-bold">•</span>
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {parsedAnalysis?.key_strengths && parsedAnalysis.key_strengths.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-ui-line-amber-900/30">
                  <div className="text-[0.6875rem] font-bold text-ui-ink-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-ui-ink-emerald-500" />
                    Candidate Evidence Highlights
                  </div>
                  <ul className="space-y-1.5">
                    {parsedAnalysis.key_strengths.map((str, i) => (
                      <li key={i} className="text-xs text-ui-body flex items-start gap-2 bg-ui-page/40 p-2 rounded-md border border-ui-line-emerald-950/50">
                        <span className="text-ui-ink-emerald-500 font-bold">✓</span>
                        <span>{str}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {parsedAnalysis?.gaps_or_risks && parsedAnalysis.gaps_or_risks.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-ui-line-amber-900/30">
                  <div className="text-[0.6875rem] font-bold text-ui-ink-rose-400 uppercase tracking-wider flex items-center gap-1.5">
                    <AlertTriangle className="h-3.5 w-3.5 text-ui-ink-rose-500" />
                    Identified Gaps & Interview Risks
                  </div>
                  <ul className="space-y-1.5">
                    {parsedAnalysis.gaps_or_risks.map((gap, i) => (
                      <li key={i} className="text-xs text-ui-body flex items-start gap-2 bg-ui-page/40 p-2 rounded-md border border-ui-line-rose-950/50">
                        <span className="text-ui-ink-rose-500 font-bold">!</span>
                        <span>{gap}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      {activeJob.job_brief && (
        <div>
          <h4 className="text-xs font-bold text-ui-muted uppercase tracking-wider mb-2">
            Executive Brief
          </h4>
          <p className="text-sm text-ui-body leading-relaxed bg-ui-page/60 p-4 rounded-xl border border-ui-line-soft">
            {activeJob.job_brief}
          </p>
        </div>
      )}

      <div>
        <h4 className="text-xs font-bold text-ui-muted uppercase tracking-wider mb-2">
          Full Job Description
        </h4>
        <div className="text-xs text-ui-body whitespace-pre-wrap leading-relaxed bg-ui-page/80 p-5 rounded-xl border border-ui-line-soft max-h-96 overflow-y-auto select-text font-mono">
          {activeJob.job_description || 'No job description text available.'}
        </div>
      </div>
    </div>
  );
};
