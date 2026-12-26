import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowLeft,
  Building2,
  Check,
  Clock,
  Copy,
  DollarSign,
  ExternalLink,
  FileCheck,
  FileText,
  Mail,
  MapPin,
  Trash2,
  UserCheck,
  X,
} from 'lucide-react';
import type { CompanyReconData, Job, JobAnalysisResult, JobDocumentsInfo } from '../types';
import { getJobIdentifierItems } from '../lib/jobIdentifiers';
import { NextActionPanel } from './NextActionPanel';
import { JobContactsTab } from './job-detail/JobContactsTab';
import { JobDocumentTab } from './job-detail/JobDocumentTab';
import { JobJdTab } from './job-detail/JobJdTab';
import { JobReconTab } from './job-detail/JobReconTab';
import { JobTimelineTab } from './job-detail/JobTimelineTab';
import { PrepareApplication } from './job-detail/PrepareApplication';

interface JobDetailModalProps {
  job: Job | null;
  onClose: () => void;
  onDeleteJob?: (jobId: string) => void;
  isLoading: boolean;
  onCadenceUpdate?: (updated: Job) => void;
}

export const JobDetailModal: React.FC<JobDetailModalProps> = ({
  job,
  onClose,
  onDeleteJob,
  isLoading,
  onCadenceUpdate,
}) => {
  const [activeTab, setActiveTab] = useState<'jd' | 'recon' | 'contacts' | 'resume' | 'cover_letter' | 'timeline'>('jd');
  const [preparing, setPreparing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<boolean>(false);
  const [copiedJobIdentifier, setCopiedJobIdentifier] = useState<string | null>(null);
  const [jobOverride, setJobOverride] = useState<{ base: Job | null; value: Job | null } | null>(null);
  const [isRematching, setIsRematching] = useState<boolean>(false);

  // Document states
  const [documentsInfo, setDocumentsInfo] = useState<JobDocumentsInfo | null>(null);
  const [isLoadingDocs, setIsLoadingDocs] = useState<boolean>(false);
  const [selectedResumeVersion, setSelectedResumeVersion] = useState<string>('');
  const [selectedCoverLetterVersion, setSelectedCoverLetterVersion] = useState<string>('');
  const [refreshKey, setRefreshKey] = useState<number>(0);
  const [isTailoring, setIsTailoring] = useState<boolean>(false);

  // Recon states
  const [isSubmittingRecon, setIsReconning] = useState<boolean>(false);

  const activeJob = jobOverride && jobOverride.base === job ? jobOverride.value : job;
  const setCurrentJob: React.Dispatch<React.SetStateAction<Job | null>> = useCallback(
    (next) => {
      setJobOverride((prev) => {
        const current = prev && prev.base === job ? prev.value : job;
        const resolved = typeof next === 'function' ? next(current) : next;
        return { base: job, value: resolved };
      });
    },
    [job]
  );

  const fetchDocuments = useCallback(async (jobId: string) => {
    setIsLoadingDocs(true);
    try {
      const res = await fetch(`/api/jobs/${jobId}/documents`);
      if (res.ok) {
        const data: JobDocumentsInfo = await res.json();
        setDocumentsInfo(data);
        if (data.resume?.latest_version) {
          setSelectedResumeVersion(data.resume.latest_version);
        }
        if (data.cover_letter?.latest_version) {
          setSelectedCoverLetterVersion(data.cover_letter.latest_version);
        }
      }
    } catch (err) {
      console.error('Failed to fetch documents:', err);
    } finally {
      setIsLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    const jobId = job?.id;
    if (!jobId) return;
    let cancelled = false;
    async function loadDocuments() {
      try {
        const res = await fetch(`/api/jobs/${jobId}/documents`);
        if (res.ok && !cancelled) {
          const data: JobDocumentsInfo = await res.json();
          if (cancelled) return;
          setDocumentsInfo(data);
          if (data.resume?.latest_version) {
            setSelectedResumeVersion(data.resume.latest_version);
          }
          if (data.cover_letter?.latest_version) {
            setSelectedCoverLetterVersion(data.cover_letter.latest_version);
          }
        }
      } catch (err) {
        console.error('Failed to fetch documents:', err);
      } finally {
        if (!cancelled) setIsLoadingDocs(false);
      }
    }
    void loadDocuments();
    return () => { cancelled = true; };
  }, [job?.id]);

  const reconPending = activeJob?.company_recon_status === 'pending' || activeJob?.company_recon_status === 'running';
  const isReconning = isSubmittingRecon || reconPending;

  useEffect(() => {
    if (!activeJob?.id || !reconPending) return;
    const jobId = activeJob.id;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      try {
        const response = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
        if (response.ok) {
          const updated = await response.json() as Job;
          if (cancelled) return;
          setCurrentJob(updated);
          if (updated.company_recon_status !== 'pending' && updated.company_recon_status !== 'running') return;
        }
      } catch { /* Keep the saved job visible while a refresh is unavailable. */ }
      if (!cancelled) timer = setTimeout(refresh, 2000);
    };
    timer = setTimeout(refresh, 2000);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [activeJob?.id, reconPending, setCurrentJob]);

  const analysisJson = activeJob?.analysis_json;
  const companyRecon = activeJob?.company_recon;
  const companyReconJson = activeJob?.company_recon_json;

  const parsedAnalysis: JobAnalysisResult | null = useMemo(() => {
    if (!analysisJson) return null;
    try {
      return JSON.parse(analysisJson) as JobAnalysisResult;
    } catch (e) {
      console.error('Failed to parse analysis_json:', e);
      return null;
    }
  }, [analysisJson]);

  const parsedRecon: CompanyReconData | null = useMemo(() => {
    if (companyRecon) return companyRecon;
    if (!companyReconJson) return null;
    try {
      return JSON.parse(companyReconJson) as CompanyReconData;
    } catch (e) {
      console.error('Failed to parse company_recon_json:', e);
      return null;
    }
  }, [companyRecon, companyReconJson]);

  const handleRematch = async () => {
    if (!activeJob?.id) return;
    setIsRematching(true);
    try {
      const res = await fetch(`/api/jobs/${activeJob.id}/rematch`, { method: 'POST' });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to rematch job');
      }
      const data = await res.json();
      if (data.job) {
        handleJobUpdated(data.job);
      }
    } catch (err: any) {
      console.error('Rematch error:', err);
      alert(`Rematch failed: ${err.message}`);
    } finally {
      setIsRematching(false);
    }
  };

  const handleRefreshDocs = () => {
    if (job?.id) {
      setRefreshKey((prev) => prev + 1);
      fetchDocuments(job.id);
    }
  };

  const handleTailorDocs = async (type: 'resume' | 'cover_letter') => {
    if (!job?.id) return;
    setIsTailoring(true);
    try {
      const apiType = type === 'cover_letter' ? 'cover-letter' : 'resume';
      const res = await fetch(`/api/jobs/${job.id}/tailor/${apiType}`, { method: 'POST' });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Failed to tailor ${apiType}`);
      }
      const data = await res.json();
      if (data.documents_info) {
        setDocumentsInfo(data.documents_info);
      } else {
        await fetchDocuments(job.id);
      }
      setRefreshKey((prev) => prev + 1);
    } catch (err: any) {
      console.error('Tailor documents error:', err);
      alert(`Tailoring failed: ${err.message}`);
    } finally {
      setIsTailoring(false);
    }
  };

  const handleRunRecon = async () => {
    if (!activeJob?.id || isReconning) return;
    setIsReconning(true);
    try {
      const res = await fetch(`/api/jobs/${activeJob.id}/recon`, { method: 'POST' });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to run company recon');
      }
      const data = await res.json();
      if (data.job) {
        setCurrentJob(data.job);
      }
    } catch (err: any) {
      console.error('Recon error:', err);
      alert(`Company Recon failed: ${err.message}`);
    } finally {
      setIsReconning(false);
    }
  };

  const handleCopyJobIdentifier = async (value: string) => {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedJobIdentifier(value);
      setTimeout(() => setCopiedJobIdentifier(null), 2500);
    } catch (err) {
      console.error('Failed to copy job identifier:', err);
    }
  };

  const handleJobUpdated = (updated: Job) => {
    setCurrentJob(updated);
    onCadenceUpdate?.(updated);
  };

  if (!job && !isLoading) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ui-overlay/75 backdrop-blur-sm animate-fadeIn">
      <div className={`bg-ui-panel border border-ui-line rounded-2xl w-full ${preparing ? 'max-w-3xl' : 'max-w-6xl'} max-h-[92vh] flex flex-col shadow-2xl overflow-hidden`}>
        {/* Modal Header */}
        <div className={`p-4 sm:p-6 border-b border-ui-line-soft bg-ui-page/80 flex items-start justify-between gap-4 overflow-y-auto ${preparing ? 'shrink-0 max-h-[32vh]' : ''}`}>
          {isLoading || !job ? (
            <div className="animate-pulse space-y-2 w-full">
              <div className="h-6 bg-ui-raised rounded w-1/3"></div>
              <div className="h-4 bg-ui-raised rounded w-1/4"></div>
            </div>
          ) : preparing ? (
            <div className="min-w-0 break-words">
              <button type="button" onClick={() => setPreparing(false)} className="flex items-center gap-1.5 text-xs font-semibold text-ui-ink-amber-400">
                <ArrowLeft size={14} /> Back to job
              </button>
              <h2 className="mt-2 text-lg font-bold text-ui-heading">{job.title} · {job.company}</h2>
            </div>
          ) : (
            <div className="min-w-0 w-full break-words">
              <div className="flex items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-ui-body flex items-center gap-1.5">
                    <Building2 className="h-4 w-4 text-ui-ink-amber-500" />
                    {job.company}
                  </span>
                  {(() => {
                    const decision = parsedAnalysis?.triage?.decision || (
                      activeJob?.suitability_score !== undefined && activeJob?.suitability_score !== null
                        ? (activeJob.suitability_score >= 90 ? 'STRONG_KNOCK' : activeJob.suitability_score >= 75 ? 'SELECTIVE_APPLY' : activeJob.suitability_score >= 60 ? 'HIGH_RISK_LOW_ROI' : 'HARD_PASS')
                        : null
                    );
                    if (!decision) return null;
                    const config = {
                      STRONG_KNOCK: { label: 'STRONG KNOCK', icon: '🎯', style: 'bg-ui-fill-emerald-950/80 text-ui-ink-emerald-400 border-ui-line-emerald-700/70' },
                      SELECTIVE_APPLY: { label: 'SELECTIVE APPLY', icon: '⚡', style: 'bg-ui-fill-amber-950/80 text-ui-ink-amber-400 border-ui-line-amber-700/70' },
                      HIGH_RISK_LOW_ROI: { label: 'HIGH RISK', icon: '⚠️', style: 'bg-ui-fill-rose-950/80 text-ui-ink-rose-400 border-ui-line-rose-800/70' },
                      HARD_PASS: { label: 'HARD PASS', icon: '⛔', style: 'bg-ui-panel text-ui-muted border-ui-line' },
                      DO_NOT_APPLY: { label: 'HARD PASS', icon: '⛔', style: 'bg-ui-panel text-ui-muted border-ui-line' },
                    }[decision] || { label: decision.replace(/_/g, ' '), icon: '📋', style: 'bg-ui-raised text-ui-body border-ui-line' };

                    return (
                      <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full border flex items-center gap-1.5 shadow-sm ${config.style}`}>
                        <span>{config.icon}</span>
                        <span>{config.label}</span>
                      </span>
                    );
                  })()}
                </div>

                {job.application && <span className="text-xs text-ui-body">Stage: {job.application.current_stage === 'knocked' ? 'Contacted' : job.application.current_stage.replaceAll('_', ' ')}</span>}
              </div>

              <h2 className="text-xl font-bold text-ui-heading">{job.title}</h2>

              <div className="flex flex-wrap items-center gap-3 mt-2 text-xs text-ui-muted">
                {job.location && (
                  <span className="flex items-center gap-1">
                    <MapPin className="h-3 w-3 text-ui-subtle" />
                    {job.location}
                  </span>
                )}
                {job.workplace_type && (
                  <span className="capitalize bg-ui-raised px-2 py-0.5 rounded">
                    {job.workplace_type}
                  </span>
                )}
                {job.salary_min && (
                  <span className="text-ui-ink-amber-400 flex items-center gap-1 font-medium">
                    <DollarSign className="h-3 w-3" />
                    ${job.salary_min.toLocaleString()}
                    {job.salary_max ? ` - $${job.salary_max.toLocaleString()}` : ''}/{job.salary_interval || 'yr'}
                  </span>
                )}
                <button type="button" onClick={() => { setConfirmDelete(false); setPreparing(true); }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-ui-line-amber-500/50 bg-ui-fill-amber-500/15 px-2.5 py-1 font-semibold text-ui-ink-amber-300 hover:bg-ui-fill-amber-500/25">
                  <FileCheck className="h-3.5 w-3.5" /> Prepare application
                </button>
                {job.job_url && (
                  <a
                    href={job.job_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold text-ui-secondary hover:text-ui-heading bg-ui-raised/90 hover:bg-ui-hover border border-ui-line/80 hover:border-ui-line-amber-500/50 rounded-lg transition-all shadow-sm group"
                    title="Open original job posting"
                  >
                    <span>Original Posting</span>
                    <ExternalLink className="h-3 w-3 text-ui-muted group-hover:text-ui-ink-amber-400 transition-colors" />
                  </a>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-[0.6875rem] text-ui-subtle">
                {getJobIdentifierItems(job).map(({ label, value }) => {
                  const isCopied = copiedJobIdentifier === value;

                  return (
                    <span key={label} className="inline-flex items-center gap-1.5">
                      <span className="font-medium text-ui-muted">{label}:</span>
                      <code className="font-mono text-ui-body select-text">{value}</code>
                      <button
                        type="button"
                        onClick={() => handleCopyJobIdentifier(value)}
                        className="inline-flex items-center rounded p-0.5 text-ui-subtle hover:bg-ui-raised hover:text-ui-ink-amber-300 transition"
                        title={`Copy ${label}`}
                        aria-label={`Copy ${label}`}
                      >
                        {isCopied ? <Check className="h-3 w-3 text-ui-ink-emerald-400" /> : <Copy className="h-3 w-3" />}
                      </button>
                      {isCopied && <span className="text-ui-ink-emerald-400">Copied</span>}
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          <button
            onClick={onClose}
            aria-label="Close job details"
            className="text-ui-muted hover:text-ui-heading p-1.5 rounded-lg hover:bg-ui-raised transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Tabs - Modern Segmented Control (Zero Horizontal Scroll) */}
        <div hidden={preparing} className="px-6 py-2.5 border-b border-ui-line-soft bg-ui-page/70 shrink-0">
          <nav className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-1 p-1 bg-ui-panel/90 border border-ui-line-soft/90 rounded-xl" aria-label="Job details tabs">
            {/* 1. Job Brief */}
            <button
              type="button"
              onClick={() => setActiveTab('jd')}
              title="Tactical Match Brief & Job Description"
              className={`flex min-w-0 flex-wrap items-center justify-center gap-1.5 py-2 px-1.5 text-[0.6875rem] xl:text-xs font-semibold rounded-lg transition-all select-none cursor-pointer ${
                activeTab === 'jd'
                  ? 'bg-ui-fill-amber-500/15 text-ui-ink-amber-300 border border-ui-line-amber-500/40 shadow-sm shadow-amber-950/30'
                  : 'text-ui-muted hover:text-ui-secondary hover:bg-ui-raised/60 border border-transparent'
              }`}
            >
              <FileText className={`h-3.5 w-3.5 shrink-0 ${activeTab === 'jd' ? 'text-ui-ink-amber-400' : 'text-ui-muted'}`} />
              <span className="whitespace-nowrap">Job Brief</span>
            </button>

            {/* 2. Company & Team Recon */}
            <button
              type="button"
              onClick={() => setActiveTab('recon')}
              title="Company Business Model & Team Intelligence Recon"
              className={`flex min-w-0 flex-wrap items-center justify-center gap-1.5 py-2 px-1.5 text-[0.6875rem] xl:text-xs font-semibold rounded-lg transition-all select-none cursor-pointer ${
                activeTab === 'recon'
                  ? 'bg-ui-fill-amber-500/15 text-ui-ink-amber-300 border border-ui-line-amber-500/40 shadow-sm shadow-amber-950/30'
                  : 'text-ui-muted hover:text-ui-secondary hover:bg-ui-raised/60 border border-transparent'
              }`}
            >
              <Building2 className={`h-3.5 w-3.5 shrink-0 ${activeTab === 'recon' ? 'text-ui-ink-amber-400' : 'text-ui-muted'}`} />
              <span className="whitespace-nowrap">Company Recon</span>
              {parsedRecon && !isReconning && activeJob?.company_recon_status !== 'failed' ? (
                <span className="px-1 py-0.5 rounded text-[0.5625rem] font-mono font-bold bg-ui-fill-emerald-950 text-ui-ink-emerald-400 border border-ui-line-emerald-800/80 shrink-0">
                  Active
                </span>
              ) : (
                <span className="px-1 py-0.5 rounded text-[0.5625rem] font-mono bg-ui-raised text-ui-subtle border border-ui-line/60 shrink-0">
                  {isReconning ? 'Running' : activeJob?.company_recon_status === 'failed' ? 'Retry' : 'Not run'}
                </span>
              )}
            </button>

            {/* 3. Gatekeeper & Outreach */}
            <button
              type="button"
              onClick={() => setActiveTab('contacts')}
              title="Gatekeeper Recon & Cold Outreach Launchpad"
              className={`flex min-w-0 flex-wrap items-center justify-center gap-1.5 py-2 px-1.5 text-[0.6875rem] xl:text-xs font-semibold rounded-lg transition-all select-none cursor-pointer ${
                activeTab === 'contacts'
                  ? 'bg-ui-fill-amber-500/15 text-ui-ink-amber-300 border border-ui-line-amber-500/40 shadow-sm shadow-amber-950/30'
                  : 'text-ui-muted hover:text-ui-secondary hover:bg-ui-raised/60 border border-transparent'
              }`}
            >
              <UserCheck className={`h-3.5 w-3.5 shrink-0 ${activeTab === 'contacts' ? 'text-ui-ink-blue-400' : 'text-ui-muted'}`} />
              <span className="whitespace-nowrap">Gatekeepers</span>
              <span className="px-1.5 py-0.5 rounded-full text-[0.5625rem] font-mono font-bold bg-ui-raised text-ui-body border border-ui-line shrink-0">
                {activeJob?.contacts?.length || 0}
              </span>
            </button>

            {/* 4. Tailored Resume */}
            <button
              type="button"
              onClick={() => setActiveTab('resume')}
              title="Typst Tailored ATS Resume"
              className={`flex min-w-0 flex-wrap items-center justify-center gap-1.5 py-2 px-1.5 text-[0.6875rem] xl:text-xs font-semibold rounded-lg transition-all select-none cursor-pointer ${
                activeTab === 'resume'
                  ? 'bg-ui-fill-amber-500/15 text-ui-ink-amber-300 border border-ui-line-amber-500/40 shadow-sm shadow-amber-950/30'
                  : 'text-ui-muted hover:text-ui-secondary hover:bg-ui-raised/60 border border-transparent'
              }`}
            >
              <FileCheck className={`h-3.5 w-3.5 shrink-0 ${activeTab === 'resume' ? 'text-ui-ink-emerald-400' : 'text-ui-muted'}`} />
              <span className="whitespace-nowrap">Resume</span>
              {documentsInfo?.resume?.available ? (
                <span className="px-1 py-0.5 rounded text-[0.5625rem] font-mono font-bold bg-ui-fill-emerald-950 text-ui-ink-emerald-400 border border-ui-line-emerald-800/80 shrink-0">
                  {documentsInfo.resume.latest_version}
                </span>
              ) : (
                <span className="px-1 py-0.5 rounded text-[0.5625rem] font-mono bg-ui-raised/80 text-ui-subtle border border-ui-line/50 shrink-0">
                  None
                </span>
              )}
            </button>

            {/* 5. Tailored Cover Letter */}
            <button
              type="button"
              onClick={() => setActiveTab('cover_letter')}
              title="Sepia De-AI Problem-First Cover Letter"
              className={`flex min-w-0 flex-wrap items-center justify-center gap-1.5 py-2 px-1.5 text-[0.6875rem] xl:text-xs font-semibold rounded-lg transition-all select-none cursor-pointer ${
                activeTab === 'cover_letter'
                  ? 'bg-ui-fill-amber-500/15 text-ui-ink-amber-300 border border-ui-line-amber-500/40 shadow-sm shadow-amber-950/30'
                  : 'text-ui-muted hover:text-ui-secondary hover:bg-ui-raised/60 border border-transparent'
              }`}
            >
              <Mail className={`h-3.5 w-3.5 shrink-0 ${activeTab === 'cover_letter' ? 'text-ui-ink-indigo-400' : 'text-ui-muted'}`} />
              <span className="whitespace-nowrap">Cover Letter</span>
              {documentsInfo?.cover_letter?.available ? (
                <span className="px-1 py-0.5 rounded text-[0.5625rem] font-mono font-bold bg-ui-fill-emerald-950 text-ui-ink-emerald-400 border border-ui-line-emerald-800/80 shrink-0">
                  {documentsInfo.cover_letter.latest_version}
                </span>
              ) : (
                <span className="px-1 py-0.5 rounded text-[0.5625rem] font-mono bg-ui-raised/80 text-ui-subtle border border-ui-line/50 shrink-0">
                  None
                </span>
              )}
            </button>

            {/* 6. Timeline Events */}
            <button
              type="button"
              onClick={() => setActiveTab('timeline')}
              title="Application Stage Event History"
              className={`flex min-w-0 flex-wrap items-center justify-center gap-1.5 py-2 px-1.5 text-[0.6875rem] xl:text-xs font-semibold rounded-lg transition-all select-none cursor-pointer ${
                activeTab === 'timeline'
                  ? 'bg-ui-fill-amber-500/15 text-ui-ink-amber-300 border border-ui-line-amber-500/40 shadow-sm shadow-amber-950/30'
                  : 'text-ui-muted hover:text-ui-secondary hover:bg-ui-raised/60 border border-transparent'
              }`}
            >
              <Clock className={`h-3.5 w-3.5 shrink-0 ${activeTab === 'timeline' ? 'text-ui-ink-amber-400' : 'text-ui-muted'}`} />
              <span className="whitespace-nowrap">Timeline</span>
              <span className="px-1.5 py-0.5 rounded-full text-[0.5625rem] font-mono font-bold bg-ui-raised text-ui-body border border-ui-line shrink-0">
                {activeJob?.timeline?.length || 0}
              </span>
            </button>
          </nav>
        </div>

        {/* Modal Body */}
        {preparing && activeJob && !isLoading && <div className="p-4 sm:p-6 overflow-y-auto flex-1">
          <PrepareApplication key={activeJob.id} job={activeJob} onTimeline={() => { setActiveTab('timeline'); setPreparing(false); }} />
        </div>}
        <div hidden={preparing} className="p-6 overflow-y-auto flex-1">
          {(activeTab === 'jd' || activeTab === 'timeline') && activeJob && <NextActionPanel key={activeJob.id} action={activeJob.next_action || {
            application_id: activeJob.application?.id || '', job_id: activeJob.id,
            title: activeJob.title, company: activeJob.company, kind: 'closed',
            label: 'Record application progress', date: null, due_date: null, state: 'closed',
            reason: 'Confirm a real event to update your application history.', basis: 'Saved job', followup_count: 0,
          }} currentStage={activeJob.application?.current_stage || 'saved'} onRecorded={async () => {
            const response = await fetch(`/api/jobs/${activeJob.id}`);
            if (!response.ok) throw new Error('Event saved. Refresh the job to load the updated timeline.');
            const updated: Job = await response.json();
            handleJobUpdated(updated);
          }} />}
          {isLoading || !job || !activeJob ? (
            <div className="flex items-center justify-center py-12">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-ui-line-amber-500"></div>
            </div>
          ) : activeTab === 'jd' ? (
            <JobJdTab
              activeJob={activeJob}
              parsedAnalysis={parsedAnalysis}
              isRematching={isRematching}
              onRematch={handleRematch}
            />
          ) : activeTab === 'recon' ? (
            <JobReconTab
              activeJob={activeJob}
              parsedRecon={parsedRecon}
              isReconning={isReconning}
              onRunRecon={handleRunRecon}
            />
          ) : activeTab === 'contacts' ? (
            <JobContactsTab
              activeJob={activeJob}
              onUpdateJob={setCurrentJob}
            />
          ) : activeTab === 'resume' ? (
            <JobDocumentTab
              job={job}
              type="resume"
              docInfo={documentsInfo?.resume}
              selectedVersion={selectedResumeVersion}
              onSelectVersion={setSelectedResumeVersion}
              refreshKey={refreshKey}
              isLoadingDocs={isLoadingDocs}
              isTailoring={isTailoring}
              parsedRecon={parsedRecon}
              onTailor={() => handleTailorDocs('resume')}
              onRefresh={handleRefreshDocs}
              onGoToRecon={() => setActiveTab('recon')}
            />
          ) : activeTab === 'cover_letter' ? (
            <JobDocumentTab
              job={job}
              type="cover_letter"
              docInfo={documentsInfo?.cover_letter}
              selectedVersion={selectedCoverLetterVersion}
              onSelectVersion={setSelectedCoverLetterVersion}
              refreshKey={refreshKey}
              isLoadingDocs={isLoadingDocs}
              isTailoring={isTailoring}
              parsedRecon={parsedRecon}
              onTailor={() => handleTailorDocs('cover_letter')}
              onRefresh={handleRefreshDocs}
              onGoToRecon={() => setActiveTab('recon')}
            />
          ) : (
            <JobTimelineTab
              key={`timeline-${activeJob.id}`}
              activeJob={activeJob}
              onJobUpdated={handleJobUpdated}
            />
          )}
        </div>

        {/* Modal Footer */}
        {!preparing && <div className="p-4 border-t border-ui-line-soft bg-ui-page/60 flex items-center justify-between">
          <div>
            {job && onDeleteJob && (
              confirmDelete ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs text-ui-ink-red-400 font-medium">Confirm delete?</span>
                  <button
                    onClick={() => { onDeleteJob(job.id); setConfirmDelete(false); }}
                    className="px-3 py-1 text-xs font-semibold bg-ui-fill-red-600 hover:bg-ui-fill-red-500 text-ui-on-color rounded-lg transition shadow-md shadow-red-950/50"
                  >
                    Yes, Delete
                  </button>
                  <button
                    onClick={() => setConfirmDelete(false)}
                    className="px-2 py-1 text-xs text-ui-muted hover:text-ui-heading transition"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  onClick={() => setConfirmDelete(true)}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-ui-ink-red-400 hover:text-ui-ink-red-300 hover:bg-ui-fill-red-950/40 border border-ui-line-red-900/50 rounded-lg transition"
                  title="Delete this job and associated records"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Delete Job</span>
                </button>
              )
            )}
          </div>

          <button
            onClick={onClose}
            className="px-4 py-2 text-xs font-medium text-ui-muted hover:text-ui-heading rounded-lg transition"
          >
            Close
          </button>
        </div>}
      </div>
    </div>
  );
};
