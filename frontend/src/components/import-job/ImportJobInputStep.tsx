import React from 'react';
import {
  Check,
  CheckCircle2,
  DownloadCloud,
  FilePlus,
  Globe,
} from 'lucide-react';
import type { DirectImportDraft } from './types';

interface ImportJobInputStepProps {
  urlInput: string;
  onUrlChange: (value: string) => void;
  isFetchingUrl: boolean;
  onFetchUrl: () => void;
  textInput: string;
  onTextChange: (value: string) => void;
  showDirectImport: boolean;
  onToggleDirectImport: () => void;
  directDraft: DirectImportDraft;
  onDirectDraftChange: (next: DirectImportDraft) => void;
  isSaving: boolean;
  onDirectImport: () => void;
  successMsg: string | null;
}

export const ImportJobInputStep: React.FC<ImportJobInputStepProps> = ({
  urlInput,
  onUrlChange,
  isFetchingUrl,
  onFetchUrl,
  textInput,
  onTextChange,
  showDirectImport,
  onToggleDirectImport,
  directDraft,
  onDirectDraftChange,
  isSaving,
  onDirectImport,
  successMsg,
}) => {
  return (
    <div className="p-6 overflow-y-auto flex-1 space-y-5">
      {/* 1. Job URL & Fetch Button */}
      <div className="space-y-1.5 bg-ui-page/70 p-4 rounded-xl border border-ui-line-soft">
        <label className="text-xs font-semibold text-ui-body flex items-center gap-1.5">
          <Globe className="h-3.5 w-3.5 text-ui-ink-amber-500" />
          <span>Job Posting URL (Optional)</span>
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            placeholder="https://www.linkedin.com/jobs/view/... or Greenhouse/careers page"
            value={urlInput}
            onChange={(e) => onUrlChange(e.target.value)}
            className="min-w-0 flex-1 bg-ui-panel border border-ui-line text-ui-secondary text-xs rounded-xl px-3.5 py-2 focus:outline-none focus:border-ui-line-amber-500"
          />
          <button
            type="button"
            onClick={onFetchUrl}
            disabled={isFetchingUrl || !urlInput.trim()}
            className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-ui-raised hover:bg-ui-hover text-ui-ink-amber-400 border border-ui-line rounded-xl transition disabled:opacity-50"
            title="Extract JD text from this webpage"
          >
            <DownloadCloud className={`h-3.5 w-3.5 ${isFetchingUrl ? 'animate-bounce text-ui-ink-amber-400' : ''}`} />
            <span>{isFetchingUrl ? 'Fetching...' : 'Fetch JD'}</span>
          </button>
        </div>
        <p className="text-[0.6875rem] text-ui-subtle">
          Click "Fetch JD" to automatically crawl the link and populate the description below.
        </p>
      </div>

      {/* 2. Job Description Textarea */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <label className="text-xs font-semibold text-ui-body">
            Job Description Text <span className="text-ui-ink-red-400">*</span>
          </label>
          {textInput && (
            <span className="text-[0.6875rem] text-ui-subtle">
              {textInput.length} chars
            </span>
          )}
        </div>
        <textarea
          rows={8}
          placeholder="Paste the full job description here (or click 'Fetch JD' above)..."
          value={textInput}
          onChange={(e) => onTextChange(e.target.value)}
          className="w-full bg-ui-page border border-ui-line text-ui-secondary text-xs rounded-xl p-3.5 focus:outline-none focus:border-ui-line-amber-500 font-mono resize-none leading-relaxed"
        />
      </div>

      {/* Direct Import Form (Expandable) */}
      <div className="border-t border-ui-line-soft pt-3">
        <button
          type="button"
          onClick={onToggleDirectImport}
          className="text-xs text-ui-ink-amber-400 hover:text-ui-ink-amber-300 font-medium flex items-center gap-1.5 transition"
        >
          <FilePlus className="h-3.5 w-3.5" />
          <span>{showDirectImport ? 'Hide Direct Import Options' : 'Need to skip AI? Import directly with manual details →'}</span>
        </button>

        {showDirectImport && (
          <div className="mt-3 p-4 bg-ui-page/70 border border-ui-line-soft rounded-xl space-y-3 animate-fadeIn">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="text-[0.6875rem] font-semibold text-ui-body block mb-1">
                  Job Title <span className="text-ui-ink-red-400">*</span>
                </label>
                <input
                  type="text"
                  placeholder="e.g. Senior Software Engineer"
                  value={directDraft.title}
                  onChange={(e) => onDirectDraftChange({ ...directDraft, title: e.target.value })}
                  className="w-full bg-ui-panel border border-ui-line text-ui-secondary text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                />
              </div>
              <div>
                <label className="text-[0.6875rem] font-semibold text-ui-body block mb-1">
                  Company Name <span className="text-ui-ink-red-400">*</span>
                </label>
                <input
                  type="text"
                  placeholder="e.g. Acme Corp"
                  value={directDraft.company}
                  onChange={(e) => onDirectDraftChange({ ...directDraft, company: e.target.value })}
                  className="w-full bg-ui-panel border border-ui-line text-ui-secondary text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="text-[0.6875rem] font-semibold text-ui-body block mb-1">
                  Location (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. San Francisco, CA or Remote"
                  value={directDraft.location}
                  onChange={(e) => onDirectDraftChange({ ...directDraft, location: e.target.value })}
                  className="w-full bg-ui-panel border border-ui-line text-ui-secondary text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                />
              </div>
              <div>
                <label className="text-[0.6875rem] font-semibold text-ui-body block mb-1">
                  Workplace Type
                </label>
                <select
                  value={directDraft.workplace}
                  onChange={(e) => onDirectDraftChange({ ...directDraft, workplace: e.target.value })}
                  className="w-full bg-ui-panel border border-ui-line text-ui-secondary text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-ui-line-amber-500"
                >
                  <option value="">Not specified</option>
                  <option value="onsite">Onsite</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="remote">Remote</option>
                </select>
              </div>
            </div>

            <div className="flex justify-end pt-1">
              <button
                type="button"
                onClick={onDirectImport}
                disabled={isSaving || !directDraft.title.trim() || !directDraft.company.trim()}
                className="px-3.5 py-1.5 text-xs font-semibold bg-ui-raised hover:bg-ui-hover text-ui-secondary border border-ui-line rounded-lg transition disabled:opacity-50 flex items-center gap-1.5"
              >
                <Check className="h-3.5 w-3.5 text-ui-ink-emerald-400" />
                <span>{isSaving ? 'Importing...' : 'Save locally without AI'}</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Success Feedback */}
      {successMsg && (
        <div className="bg-ui-fill-emerald-950/40 border border-ui-line-emerald-800/60 rounded-xl p-2.5 flex items-center gap-2 text-xs text-ui-ink-emerald-300">
          <CheckCircle2 className="h-4 w-4 text-ui-ink-emerald-400 flex-shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}
    </div>
  );
};
