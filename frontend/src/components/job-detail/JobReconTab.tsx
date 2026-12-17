import React from 'react';
import {
  Briefcase,
  Building2,
  DollarSign,
  RefreshCw,
  Sparkles,
  Target,
} from 'lucide-react';
import type { CompanyReconData, Job } from '../../types';
import { useTimeSettings } from '../../timeSettings';
import { formatDateTime } from '../../lib/time';

interface JobReconTabProps {
  activeJob: Job;
  parsedRecon: CompanyReconData | null;
  isReconning: boolean;
  onRunRecon: () => void;
}

export const JobReconTab: React.FC<JobReconTabProps> = ({
  activeJob,
  parsedRecon,
  isReconning,
  onRunRecon,
}) => {
  const { settings } = useTimeSettings();

  return (
    <div className="space-y-6">
      {/* Recon Header & Action Bar */}
      <div className="bg-ui-page/80 border border-ui-line-soft rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 shadow-md">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-ui-fill-amber-500/10 border border-ui-line-amber-500/30 flex items-center justify-center text-ui-ink-amber-400">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-ui-heading flex items-center gap-2">
              <span>Company & Department Recon Intelligence</span>
              {parsedRecon && (
                <span className="text-[0.625rem] font-mono px-2 py-0.5 rounded bg-ui-fill-emerald-500/10 text-ui-ink-emerald-300 border border-ui-line-emerald-500/30">
                  AI research
                </span>
              )}
            </h3>
            <p className="text-xs text-ui-muted mt-0.5">
              Strategic business model, department charter, and direct supervisor pain points.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={onRunRecon}
            disabled={isReconning}
            className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-xl bg-ui-fill-amber-500/10 hover:bg-ui-fill-amber-500/20 text-ui-ink-amber-300 border border-ui-line-amber-500/40 transition shadow-sm disabled:opacity-50 cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isReconning ? 'animate-spin text-ui-ink-amber-400' : ''}`} />
            <span>{isReconning ? 'Executing Recon...' : activeJob.company_recon_status === 'failed' ? 'Retry Recon' : parsedRecon ? 'Re-run Recon' : 'Run Recon Now'}</span>
          </button>
        </div>
      </div>

      <div role="status" aria-live="polite" className="text-sm text-ui-body">
        {isReconning ? 'Company Recon is running. You can close this window; results will be saved to this job.'
          : activeJob.company_recon_status === 'failed' ? 'Company Recon failed or was interrupted. Your job is saved. Check AI settings, then retry.'
          : null}
      </div>

      {!parsedRecon ? (
        <div className="text-center py-12 border border-dashed border-ui-line-soft rounded-xl space-y-3 bg-ui-page/40">
          <Building2 className="h-10 w-10 text-ui-faint mx-auto" />
          <div>
            <p className="text-sm font-semibold text-ui-body">{isReconning ? 'Researching company and department...'
              : activeJob.company_recon_status === 'failed' ? 'Company research is unavailable.' : 'No company reconnaissance performed yet.'}</p>
            <p className="text-xs text-ui-subtle mt-1 max-w-md mx-auto">
              Analyze employer monetization, macro headwinds, target department charter, and hiring manager anxieties to power high-conversion outreach.
            </p>
          </div>
          <button
            onClick={onRunRecon}
            disabled={isReconning}
            className="px-4 py-2 text-xs font-bold rounded-xl bg-ui-fill-amber-600 hover:bg-ui-fill-amber-500 text-ui-on-action transition shadow-lg shadow-amber-950/50 inline-flex items-center gap-2"
          >
            <Sparkles className="h-4 w-4" />
            <span>{isReconning ? 'Executing Recon...' : activeJob.company_recon_status === 'failed' ? 'Retry Company Recon' : 'Run Strategic Recon Now'}</span>
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Meta badges */}
          <div className="flex flex-wrap items-center gap-2 text-xs text-ui-muted">
            <span className="font-semibold text-ui-secondary">{parsedRecon.company_name}</span>
            {parsedRecon.company_stage?.funding_or_tier && (
              <span className="px-2 py-0.5 rounded bg-ui-raised text-ui-body border border-ui-line">
                {parsedRecon.company_stage.funding_or_tier}
              </span>
            )}
            {parsedRecon.company_stage?.market_standing && (
              <span className="px-2 py-0.5 rounded bg-ui-fill-blue-500/10 text-ui-ink-blue-300 border border-ui-line-blue-500/20">
                {parsedRecon.company_stage.market_standing}
              </span>
            )}
            {parsedRecon.researched_at && (
              <span className="text-ui-subtle text-[0.6875rem] font-mono ml-auto">
                Analyzed: {formatDateTime(parsedRecon.researched_at, settings.timezone)}
              </span>
            )}
          </div>

          {/* 2-Column Core Intelligence Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Card 1: Business Model & Revenue Engine */}
            <div className="bg-ui-page/80 border border-ui-line-soft rounded-xl p-4 space-y-3 flex flex-col justify-between">
              <div className="space-y-3">
                <div className="flex items-center justify-between pb-2 border-b border-ui-line-soft">
                  <span className="text-xs font-bold text-ui-ink-amber-400 uppercase tracking-wider flex items-center gap-1.5">
                    <DollarSign className="h-4 w-4 text-ui-ink-amber-500" />
                    Business Model & Revenue Engine
                  </span>
                </div>

                {parsedRecon.business_model?.revenue_engine && (
                  <div>
                    <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase block">Monetization Engine</span>
                    <p className="text-xs text-ui-secondary mt-0.5 leading-relaxed">{parsedRecon.business_model.revenue_engine}</p>
                  </div>
                )}

                {parsedRecon.business_model?.target_customers && (
                  <div>
                    <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase block">Target Customers</span>
                    <p className="text-xs text-ui-body mt-0.5 leading-relaxed">{parsedRecon.business_model.target_customers}</p>
                  </div>
                )}

                {parsedRecon.business_model?.value_proposition && (
                  <div>
                    <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase block">Value Proposition & Moat</span>
                    <p className="text-xs text-ui-body mt-0.5 leading-relaxed">{parsedRecon.business_model.value_proposition}</p>
                  </div>
                )}

                {parsedRecon.business_model?.macro_challenges && (
                  <div className="bg-ui-fill-amber-950/20 p-3 rounded-lg border border-ui-line-amber-900/40 text-xs text-ui-ink-amber-200/90 leading-relaxed">
                    <span className="font-bold text-ui-ink-amber-300 block mb-1">⚠️ Macro Bottlenecks & Friction:</span>
                    {parsedRecon.business_model.macro_challenges}
                  </div>
                )}
              </div>

              {parsedRecon.company_stage?.scale_and_momentum && (
                <div className="pt-2 border-t border-ui-line-soft text-[0.6875rem] text-ui-muted">
                  <span className="font-medium text-ui-body">Scale & Momentum: </span>
                  {parsedRecon.company_stage.scale_and_momentum}
                </div>
              )}
            </div>

            {/* Card 2: Department Charter & Direct Supervisor */}
            <div className="bg-ui-page/80 border border-ui-line-soft rounded-xl p-4 space-y-3 flex flex-col justify-between">
              <div className="space-y-3">
                <div className="flex items-center justify-between pb-2 border-b border-ui-line-soft">
                  <span className="text-xs font-bold text-ui-ink-blue-400 uppercase tracking-wider flex items-center gap-1.5">
                    <Briefcase className="h-4 w-4 text-ui-ink-blue-500" />
                    Department Charter & Supervisor Pressure
                  </span>
                  {parsedRecon.department_intel?.role_archetype && (
                    <span className="text-[0.625rem] font-bold px-2 py-0.5 rounded bg-ui-fill-blue-500/20 text-ui-ink-blue-300 border border-ui-line-blue-500/30">
                      {parsedRecon.department_intel.role_archetype}
                    </span>
                  )}
                </div>

                {parsedRecon.department_intel?.team_name && (
                  <div>
                    <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase block">Target Team / Unit</span>
                    <p className="text-xs font-mono font-semibold text-ui-ink-blue-200 mt-0.5">{parsedRecon.department_intel.team_name}</p>
                  </div>
                )}

                {parsedRecon.department_intel?.team_charter && (
                  <div>
                    <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase block">Department Mission</span>
                    <p className="text-xs text-ui-secondary mt-0.5 leading-relaxed">{parsedRecon.department_intel.team_charter}</p>
                  </div>
                )}

                {parsedRecon.department_intel?.hiring_manager_profile && (
                  <div>
                    <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase block">Deduced Direct Supervisor</span>
                    <p className="text-xs text-ui-body mt-0.5 font-medium">{parsedRecon.department_intel.hiring_manager_profile}</p>
                  </div>
                )}

                {parsedRecon.department_intel?.manager_core_pressure && (
                  <div className="bg-ui-fill-blue-950/20 p-3 rounded-lg border border-ui-line-blue-900/40 text-xs text-ui-ink-blue-200/90 leading-relaxed">
                    <span className="font-bold text-ui-ink-blue-300 block mb-1">🔥 Direct Supervisor Core Anxiety:</span>
                    {parsedRecon.department_intel.manager_core_pressure}
                  </div>
                )}
              </div>

              <div className="pt-2 border-t border-ui-line-soft text-[0.6875rem] text-ui-muted flex items-center justify-between">
                <span>Injected into Knock Outreach</span>
                <span className="text-ui-ink-emerald-400 font-semibold">Active Fuel</span>
              </div>
            </div>
          </div>

          {/* Strategic Alignment Card */}
          {parsedRecon.strategic_positioning_for_candidate && (
            <div className="bg-ui-page/60 border border-ui-line-soft rounded-xl p-4 space-y-2">
              <div className="text-xs font-bold text-ui-body uppercase tracking-wider flex items-center gap-1.5">
                <Target className="h-4 w-4 text-ui-ink-emerald-400" />
                Downstream Document & Outreach Alignment
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                {parsedRecon.strategic_positioning_for_candidate.tailor_summary_angle && (
                  <div className="bg-ui-panel/70 p-3 rounded-lg border border-ui-line-soft space-y-1">
                    <span className="text-ui-ink-emerald-400 font-semibold block text-[0.6875rem]">📄 Tailor Summary Angle:</span>
                    <p className="text-ui-body leading-relaxed">{parsedRecon.strategic_positioning_for_candidate.tailor_summary_angle}</p>
                  </div>
                )}
                {parsedRecon.strategic_positioning_for_candidate.cover_letter_hook_angle && (
                  <div className="bg-ui-panel/70 p-3 rounded-lg border border-ui-line-soft space-y-1">
                    <span className="text-ui-ink-amber-400 font-semibold block text-[0.6875rem]">✉️ Cover Letter Problem-First Hook:</span>
                    <p className="text-ui-body leading-relaxed">{parsedRecon.strategic_positioning_for_candidate.cover_letter_hook_angle}</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
