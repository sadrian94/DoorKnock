import React, { useState } from 'react';
import {
  Building2,
  Check,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Mail,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import type { CompanyReconData, DocumentTypeInfo, Job } from '../../types';

interface JobDocumentTabProps {
  job: Job;
  type: 'resume' | 'cover_letter';
  docInfo: DocumentTypeInfo | undefined;
  selectedVersion: string;
  onSelectVersion: (version: string) => void;
  refreshKey: number;
  isLoadingDocs: boolean;
  isTailoring: boolean;
  parsedRecon: CompanyReconData | null;
  onTailor: () => void;
  onRefresh: () => void;
  onGoToRecon: () => void;
}

export const JobDocumentTab: React.FC<JobDocumentTabProps> = ({
  job,
  type,
  docInfo,
  selectedVersion,
  onSelectVersion,
  refreshKey,
  isLoadingDocs,
  isTailoring,
  parsedRecon,
  onTailor,
  onRefresh,
  onGoToRecon,
}) => {
  const [copiedPrompt, setCopiedPrompt] = useState<boolean>(false);

  const docTitle = type === 'resume' ? 'Resume' : 'Cover Letter';
  const apiDocType = type === 'resume' ? 'resume' : 'cover-letter';
  const activeVersionData = docInfo?.versions.find((v) => v.version === selectedVersion) || docInfo?.versions[0];
  const previewUrl = `/api/jobs/${job.id}/documents/${apiDocType}?version=${encodeURIComponent(selectedVersion || '')}&t=${refreshKey}`;
  const downloadUrl = `/api/jobs/${job.id}/documents/${apiDocType}?version=${encodeURIComponent(selectedVersion || '')}&download=true`;
  const downloadFileName = activeVersionData?.download_filename || docInfo?.download_filename || `${docTitle}.pdf`;

  if (!docInfo?.available) {
    const agentChatPrompt = `Tailor only the ${docTitle.toLowerCase()} for ${job.title} at ${job.company} (Job ID: ${job.id})`;
    return (
      <div className="flex flex-col items-center justify-center py-12 px-6 bg-ui-page/40 border border-dashed border-ui-line-soft rounded-2xl text-center">
        <div className="p-3.5 bg-ui-raised/80 rounded-2xl text-ui-muted mb-3 border border-ui-line">
          {type === 'resume' ? <FileText className="h-8 w-8 text-ui-ink-amber-500/80" /> : <Mail className="h-8 w-8 text-ui-ink-amber-500/80" />}
        </div>
        <h3 className="text-base font-semibold text-ui-heading mb-1">
          No {docTitle} Generated Yet
        </h3>
        <p className="text-xs text-ui-muted max-w-md mb-4 leading-relaxed">
          Create this document with DoorKnock's Typst engine, or ask your AI Agent to draft it in chat.
        </p>

        {/* Workflow Awareness: Company Recon Status */}
        {parsedRecon ? (
          <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-ui-fill-emerald-950/40 border border-ui-line-emerald-800/50 text-ui-ink-emerald-300 text-xs mb-4 max-w-lg w-full text-left">
            <Sparkles className="h-4 w-4 text-ui-ink-emerald-400 shrink-0" />
            <span className="text-[0.6875rem] leading-relaxed">
              <strong>Recon Active:</strong> Tailoring will automatically align with {parsedRecon.department_intel?.team_name || 'department'} frictions and business model hooks.
            </span>
          </div>
        ) : (
          <div className="flex items-center justify-between gap-3 px-3.5 py-2 rounded-xl bg-ui-fill-amber-950/30 border border-ui-line-amber-800/40 text-ui-ink-amber-200 text-xs mb-4 max-w-lg w-full text-left">
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-ui-ink-amber-400 shrink-0" />
              <span className="text-[0.6875rem] text-ui-ink-amber-200/90 leading-relaxed">
                Tip: Run <strong>Company Recon</strong> first to feed strategic business model & department hooks into your documents.
              </span>
            </div>
            <button
              type="button"
              onClick={onGoToRecon}
              className="text-[0.6875rem] font-semibold text-ui-ink-amber-400 hover:text-ui-ink-amber-300 underline shrink-0 cursor-pointer"
            >
              Go to Recon
            </button>
          </div>
        )}

        <button
          onClick={onTailor}
          disabled={isTailoring}
          className="flex items-center gap-2 px-5 py-2.5 text-xs font-bold bg-ui-fill-amber-600 hover:bg-ui-fill-amber-500 text-ui-on-action rounded-xl shadow-lg shadow-amber-950/50 transition mb-4 disabled:opacity-50 cursor-pointer"
        >
          <Sparkles className={`h-4 w-4 ${isTailoring ? 'animate-spin text-ui-on-action-icon' : 'text-ui-on-action-icon'}`} />
          <span>{isTailoring ? 'Tailoring with Typst...' : `✨ Tailor ${docTitle} Now`}</span>
        </button>

        {/* AI Prompt Box: Option 1 (Chat with Agent) */}
        <div className="w-full max-w-lg bg-ui-panel border border-ui-line-soft rounded-xl p-3 text-left mb-4 shadow-inner">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[0.6875rem] font-semibold text-ui-muted uppercase tracking-wider">
              Ask Agent in Chat (Option 1)
            </span>
            <button
              onClick={() => {
                navigator.clipboard.writeText(agentChatPrompt);
                setCopiedPrompt(true);
                setTimeout(() => setCopiedPrompt(false), 2000);
              }}
              className="flex items-center gap-1 text-xs text-ui-ink-amber-400 hover:text-ui-ink-amber-300 transition cursor-pointer"
            >
              {copiedPrompt ? <Check className="h-3.5 w-3.5 text-ui-ink-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              <span>{copiedPrompt ? 'Copied' : 'Copy Prompt'}</span>
            </button>
          </div>
          <p className="text-xs text-ui-secondary bg-ui-page p-2.5 rounded border border-ui-line-soft/80 select-all leading-relaxed font-sans">
            {agentChatPrompt}
          </p>
        </div>

        <button
          onClick={onRefresh}
          disabled={isLoadingDocs || isTailoring}
          className="flex items-center gap-2 px-4 py-2 text-xs font-semibold bg-ui-raised hover:bg-ui-hover text-ui-heading rounded-xl border border-ui-line transition shadow cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoadingDocs ? 'animate-spin text-ui-ink-amber-400' : ''}`} />
          <span>Check for Generated PDF</span>
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Document Header Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-ui-page/80 border border-ui-line-soft rounded-xl">
        <div className="flex items-center gap-3">
          <label className="text-xs text-ui-muted font-medium">Version:</label>
          <select
            value={selectedVersion}
            onChange={(e) => onSelectVersion(e.target.value)}
            className="bg-ui-raised border border-ui-line text-ui-secondary text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-ui-line-amber-500 font-mono font-medium"
          >
            {docInfo.versions.map((v) => (
              <option key={v.version} value={v.version}>
                {v.version} {v.version === docInfo.latest_version ? '(Latest)' : ''}
              </option>
            ))}
          </select>

          {activeVersionData && (
            <span className="text-[0.6875rem] text-ui-muted hidden sm:inline font-mono">
              {(activeVersionData.size_bytes / 1024).toFixed(1)} KB • {activeVersionData.download_filename || activeVersionData.filename}
            </span>
          )}

          {parsedRecon ? (
            <span className="hidden lg:inline-flex items-center gap-1 px-2 py-0.5 rounded text-[0.625rem] font-medium bg-ui-fill-emerald-950/80 text-ui-ink-emerald-300 border border-ui-line-emerald-800/60" title="Tailored using Company Recon business model and department hooks">
              <Sparkles className="h-3 w-3 text-ui-ink-emerald-400" />
              <span>Recon Intel Synced</span>
            </span>
          ) : (
            <button
              type="button"
              onClick={onGoToRecon}
              className="hidden lg:inline-flex items-center gap-1 px-2 py-0.5 rounded text-[0.625rem] font-medium bg-ui-fill-amber-950/40 text-ui-ink-amber-300/80 border border-ui-line-amber-900/60 hover:text-ui-ink-amber-200 hover:border-ui-line-amber-700 transition cursor-pointer"
              title="Run Company Recon to unlock deeper business model hooks"
            >
              <Building2 className="h-3 w-3 text-ui-ink-amber-400" />
              <span>Run Recon for Deep Hooks</span>
            </button>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={onTailor}
            disabled={isTailoring}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-ui-raised hover:bg-ui-hover text-ui-ink-amber-300 font-medium rounded-lg transition border border-ui-line-amber-900/40 disabled:opacity-50 cursor-pointer"
            title={`Re-tailor ${docTitle} with Typst`}
          >
            <Sparkles className={`h-3.5 w-3.5 ${isTailoring ? 'animate-spin' : ''}`} />
            <span>{isTailoring ? 'Tailoring...' : `Re-tailor ${docTitle}`}</span>
          </button>

          <button
            onClick={onRefresh}
            disabled={isLoadingDocs || isTailoring}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-ui-raised hover:bg-ui-hover text-ui-secondary rounded-lg transition border border-ui-line"
            title="Refresh document status"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoadingDocs ? 'animate-spin text-ui-ink-amber-400' : ''}`} />
            <span>Refresh</span>
          </button>

          <a
            href={previewUrl}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-ui-raised hover:bg-ui-hover text-ui-secondary rounded-lg transition border border-ui-line"
            title="Open full PDF in new tab"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            <span>Open Tab</span>
          </a>

          <a
            href={downloadUrl}
            download={downloadFileName}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-ui-fill-amber-600 hover:bg-ui-fill-amber-500 text-ui-on-action font-medium rounded-lg transition shadow shadow-amber-950/40"
            title={`Download as ${downloadFileName}`}
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download PDF</span>
          </a>
        </div>
      </div>

      {/* Embedded PDF iframe */}
      <div className="relative w-full h-[66vh] rounded-xl overflow-hidden border border-ui-line-soft bg-ui-page shadow-2xl flex flex-col">
        <iframe
          src={previewUrl}
          className="w-full h-full border-0 bg-ui-panel"
          title={`${docTitle} Preview`}
        />
      </div>
    </div>
  );
};
