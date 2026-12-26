import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Sparkles,
  X,
} from 'lucide-react';
import type { JobAnalysisResult } from '../types';
import { ImportJobAnalysisStep } from './import-job/ImportJobAnalysisStep';
import { ImportJobInputStep } from './import-job/ImportJobInputStep';
import {
  EMPTY_DIRECT_IMPORT_DRAFT,
  EMPTY_EDITED_META,
  type DirectImportDraft,
  type EditedJobMeta,
} from './import-job/types';

interface ImportJobModalProps {
  isOpen: boolean;
  onClose: () => void;
  onJobImported: () => void;
}

export const ImportJobModal: React.FC<ImportJobModalProps> = ({
  isOpen,
  onClose,
  onJobImported,
}) => {
  const [runRecon, setRunRecon] = useState(false);
  const [urlInput, setUrlInput] = useState('');
  const [textInput, setTextInput] = useState('');
  const [isFetchingUrl, setIsFetchingUrl] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<JobAnalysisResult | null>(null);

  const [isEditingMeta, setIsEditingMeta] = useState(false);
  const [editedMeta, setEditedMeta] = useState<EditedJobMeta>(EMPTY_EDITED_META);

  const [showDirectImport, setShowDirectImport] = useState(false);
  const [directDraft, setDirectDraft] = useState<DirectImportDraft>(EMPTY_DIRECT_IMPORT_DRAFT);

  const resetForm = useCallback(() => {
    setRunRecon(false);
    setUrlInput('');
    setTextInput('');
    setIsFetchingUrl(false);
    setIsAnalyzing(false);
    setIsSaving(false);
    setErrorMsg(null);
    setSuccessMsg(null);
    setAnalysis(null);
    setIsEditingMeta(false);
    setShowDirectImport(false);
    setDirectDraft(EMPTY_DIRECT_IMPORT_DRAFT);
    setEditedMeta(EMPTY_EDITED_META);
  }, []);

  const handleClose = useCallback(() => {
    resetForm();
    onClose();
  }, [resetForm, onClose]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handleClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, handleClose]);

  if (!isOpen) return null;

  const handleFetchUrl = async () => {
    setErrorMsg(null);
    setSuccessMsg(null);

    if (!urlInput.trim().startsWith('http')) {
      setErrorMsg('Please enter a valid URL starting with http:// or https://');
      return;
    }

    try {
      setIsFetchingUrl(true);
      const res = await fetch('/api/jobs/fetch-url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: urlInput.trim() }),
      });

      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || 'Failed to fetch webpage text.');
      } else {
        setTextInput(data.text);
        const method = data.extraction_method ? ` using ${data.extraction_method}` : '';
        setSuccessMsg(`Fetched ${data.text.length} characters${method}. Review or edit the job description below.`);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Error connecting to URL fetcher.');
    } finally {
      setIsFetchingUrl(false);
    }
  };

  const handleAnalyze = async () => {
    setErrorMsg(null);
    setSuccessMsg(null);
    setAnalysis(null);

    if (textInput.trim().length < 30) {
      setErrorMsg('Job description is too short. Please paste JD text or use the "Fetch JD" button above.');
      return;
    }

    try {
      setIsAnalyzing(true);
      const res = await fetch('/api/jobs/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: textInput.trim(),
          url: urlInput.trim() || undefined,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.detail || 'Failed to analyze job posting.');
      } else {
        setAnalysis(data);
        setEditedMeta({
          title: data.title || '',
          company: data.company || '',
          company_url: data.company_url || '',
          location: data.location || '',
          workplace_type: data.workplace_type || '',
          salary_min: data.salary_min ?? '',
          salary_max: data.salary_max ?? '',
          salary_currency: data.salary_currency || 'USD',
          salary_interval: data.salary_interval || 'year',
        });
        setIsEditingMeta(false);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Error communicating with analysis service.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleSaveToDoorKnock = async () => {
    if (!analysis) return;
    try {
      setIsSaving(true);
      setErrorMsg(null);

      const titleToSave = (editedMeta.title || analysis.title || '').trim();
      const companyToSave = (editedMeta.company || analysis.company || '').trim();

      if (!titleToSave || !companyToSave) {
        setErrorMsg('Job Title and Company Name cannot be empty.');
        setIsSaving(false);
        return;
      }

      const salaryMinVal = editedMeta.salary_min !== '' ? Number(editedMeta.salary_min) : (analysis.salary_min ?? null);
      const salaryMaxVal = editedMeta.salary_max !== '' ? Number(editedMeta.salary_max) : (analysis.salary_max ?? null);

      const payload = {
        run_recon: runRecon,
        title: titleToSave,
        company: companyToSave,
        company_url: (editedMeta.company_url || analysis.company_url || '').trim() || null,
        location: (editedMeta.location || analysis.location || '').trim() || null,
        workplace_type: editedMeta.workplace_type || null,
        salary_min: salaryMinVal !== null && !isNaN(salaryMinVal) ? salaryMinVal : null,
        salary_max: salaryMaxVal !== null && !isNaN(salaryMaxVal) ? salaryMaxVal : null,
        salary_currency: editedMeta.salary_currency || analysis.salary_currency || 'USD',
        salary_interval: editedMeta.salary_interval || analysis.salary_interval || 'year',
        job_url: analysis.source_url || (urlInput.trim() ? urlInput.trim() : null),
        job_description: analysis.raw_text || textInput,
        job_brief: analysis.job_brief,
        suitability_score: analysis.suitability_score,
        suitability_reason: analysis.suitability_reason,
        analysis_json: JSON.stringify({
          ...analysis,
          title: titleToSave,
          company: companyToSave,
          location: (editedMeta.location || analysis.location || '').trim() || null,
          workplace_type: editedMeta.workplace_type || null,
          salary_min: salaryMinVal !== null && !isNaN(salaryMinVal) ? salaryMinVal : null,
          salary_max: salaryMaxVal !== null && !isNaN(salaryMaxVal) ? salaryMaxVal : null,
          salary_interval: editedMeta.salary_interval || analysis.salary_interval || 'year',
        }),
        source: 'direct_import',
      };

      const res = await fetch('/api/jobs/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        handleClose();
        onJobImported();
      } else {
        const err = await res.json().catch(() => ({}));
        setErrorMsg(err.detail || 'Failed to save job into database.');
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Error saving job.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleDirectImport = async () => {
    setErrorMsg(null);
    const title = directDraft.title.trim();
    const company = directDraft.company.trim();

    if (!title || !company) {
      setErrorMsg('Job Title and Company Name are required for direct import.');
      return;
    }

    const jdText = textInput.trim() || (urlInput.trim() ? `Imported from ${urlInput.trim()}` : `Role: ${title} at ${company}`);

    try {
      setIsSaving(true);
      setErrorMsg(null);

      const res = await fetch('/api/jobs/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          run_recon: false,
          title,
          company,
          location: directDraft.location.trim() || null,
          workplace_type: directDraft.workplace || null,
          job_url: urlInput.trim() || null,
          job_description: jdText,
          job_brief: `${title} at ${company}`,
          suitability_reason: 'Directly imported without AI analysis.',
          source: 'direct_import',
        }),
      });

      if (res.ok) {
        handleClose();
        onJobImported();
      } else {
        const err = await res.json().catch(() => ({}));
        setErrorMsg(err.detail || 'Failed to directly import job into database.');
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Error saving job.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ui-overlay/80 backdrop-blur-sm animate-fadeIn">
      <div className="bg-ui-panel border border-ui-line rounded-2xl w-full max-w-3xl max-h-[92vh] flex flex-col shadow-2xl overflow-hidden">
        {/* Modal Header */}
        <div className="p-5 border-b border-ui-line-soft bg-ui-page/80 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-ui-fill-amber-500/20 border border-ui-line-amber-500/30 flex items-center justify-center text-ui-ink-amber-400">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-ui-heading">Import & Analyze Job</h2>
              <p className="text-xs text-ui-muted">
                Provide a Job URL or paste raw JD text, then analyze fit against your Master Resume.
              </p>
            </div>
          </div>

          <button
            onClick={handleClose}
            className="text-ui-muted hover:text-ui-heading p-1.5 rounded-lg hover:bg-ui-raised transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {analysis?.excerpt_used && <p className="px-5 pt-3 text-xs text-ui-ink-amber-400" role="status">Only the beginning and end were analyzed. Check requirements in the middle before relying on the score. The full description will be saved.</p>}
        {/* Global Error Banner */}
        {errorMsg && (
          <div className="mx-6 mt-4 bg-ui-fill-red-950/40 border border-ui-line-red-800/60 rounded-xl p-3 flex items-start justify-between gap-2 text-xs text-ui-ink-red-300 animate-fadeIn">
            <div className="flex items-start gap-2">
              <AlertCircle className="h-4 w-4 text-ui-ink-red-400 flex-shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <span className="font-semibold">Notice:</span>
                <p className="text-ui-body">{errorMsg}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setErrorMsg(null)}
              className="text-ui-muted hover:text-ui-heading p-0.5 rounded transition"
              aria-label="Dismiss error"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Step Body */}
        {!analysis ? (
          <ImportJobInputStep
            urlInput={urlInput}
            onUrlChange={setUrlInput}
            isFetchingUrl={isFetchingUrl}
            onFetchUrl={handleFetchUrl}
            textInput={textInput}
            onTextChange={setTextInput}
            showDirectImport={showDirectImport}
            onToggleDirectImport={() => setShowDirectImport(!showDirectImport)}
            directDraft={directDraft}
            onDirectDraftChange={setDirectDraft}
            isSaving={isSaving}
            onDirectImport={handleDirectImport}
            successMsg={successMsg}
          />
        ) : (
          <ImportJobAnalysisStep
            analysis={analysis}
            isEditingMeta={isEditingMeta}
            editedMeta={editedMeta}
            onToggleEditMeta={() => setIsEditingMeta(!isEditingMeta)}
            onChangeEditedMeta={setEditedMeta}
          />
        )}

        {analysis ? (
          <label className="flex items-start gap-2 px-4 py-3 text-xs text-ui-body">
            <input type="checkbox" checked={runRecon} disabled={isSaving} onChange={e => setRunRecon(e.target.checked)} />
            Research this company on save (new jobs only). Shares company, role, URL and job description with your AI provider.
          </label>
        ) : !showDirectImport && (
          <p className="px-4 pb-2 text-xs text-ui-muted">Analyze Match shares the posting and relevant experience with your AI provider.</p>
        )}
        {/* Modal Footer */}
        <div className="p-4 border-t border-ui-line-soft bg-ui-page/80 flex flex-wrap gap-2 items-center justify-between">
          <div>
            {analysis && (
              <button
                onClick={() => { setRunRecon(false); setAnalysis(null); }}
                className="text-xs text-ui-muted hover:text-ui-heading px-2 py-1 transition cursor-pointer"
              >
                ← Back to Input
              </button>
            )}
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleClose}
              className="px-4 py-2 text-xs font-medium text-ui-muted hover:text-ui-heading rounded-lg transition cursor-pointer"
            >
              Cancel
            </button>

            {!analysis && showDirectImport ? null : !analysis ? (
              <button
                onClick={handleAnalyze}
                disabled={isAnalyzing || textInput.trim().length < 30}
                className="flex items-center gap-2 px-4 py-2 text-xs font-semibold bg-ui-fill-amber-600 hover:bg-ui-fill-amber-500 text-ui-on-action rounded-xl shadow-lg shadow-amber-950/50 transition disabled:opacity-50 cursor-pointer"
              >
                <Sparkles className={`h-3.5 w-3.5 ${isAnalyzing ? 'animate-spin' : ''}`} />
                <span>{isAnalyzing ? 'Analyzing Match...' : 'Analyze Match'}</span>
              </button>
            ) : (
              <button
                onClick={handleSaveToDoorKnock}
                disabled={isSaving}
                className="flex items-center gap-2 px-4 py-2 text-xs font-semibold bg-ui-fill-emerald-600 hover:bg-ui-fill-emerald-500 text-ui-on-color rounded-xl shadow-lg shadow-emerald-950/50 transition disabled:opacity-50 cursor-pointer"
              >
                <span>{isSaving ? 'Saving...' : runRecon ? 'Save & Start Company Recon' : 'Save Job'}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ImportJobModal;
