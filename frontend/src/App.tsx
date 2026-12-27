import React, { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { SavedJobsView } from './components/SavedJobsView';
import type { Listing } from './lib/discovery';
import { KanbanBoard } from './components/KanbanBoard';
import { JobDetailModal } from './components/JobDetailModal';
import { SettingsView } from './components/SettingsView';
import { DashboardView } from './components/DashboardView';
import type { Job, KanbanBoardResponse, DashboardSummary } from './types';
import { useTimeSettings } from './timeSettings';
import { useCollection } from './hooks/useCollection';

const ImportJobModal = React.lazy(() => import('./components/ImportJobModal'));

function savedJobsFrom(body: unknown): Job[] {
  const jobs = (body as { jobs?: unknown } | null)?.jobs;
  if (!Array.isArray(jobs)) throw new Error('Invalid saved jobs response');
  return jobs;
}

function pipelineFrom(body: unknown): KanbanBoardResponse {
  const board = body as KanbanBoardResponse | null;
  if (!board?.stages || typeof board.stages !== 'object' || Array.isArray(board.stages) ||
      !Object.values(board.stages).every(Array.isArray) || !Number.isInteger(board.total_applications) || board.total_applications < 0) {
    throw new Error('Invalid pipeline response');
  }
  return board;
}

function CollectionNotice({ label, stale, retry }: { label: string; stale: boolean; retry: () => void }) {
  return <div role="alert" className="mx-auto my-4 max-w-7xl px-6 text-sm text-ui-body">
    {stale ? `Could not refresh ${label}. Showing the last successful result.` : `Could not load ${label}.`}
    <button type="button" onClick={retry} className="ml-3 font-semibold text-ui-ink-amber-400 underline">Retry</button>
  </div>;
}

type Tab = 'dashboard' | 'saved' | 'kanban' | 'settings';
const tabFromHash = (): Tab => {
  const value = window.location.hash.slice(1);
  return value === 'saved' || value === 'kanban' || value === 'settings' ? value : 'dashboard';
};

export const App: React.FC = () => {
  const { settings: timeSettings } = useTimeSettings();
  const [currentTab, setCurrentTab] = useState<Tab>(tabFromHash);
  const changeTab = (tab: Tab) => {
    window.location.hash = tab;
    setCurrentTab(tab);
  };
  const { data: savedJobs, status: jobsStatus, refresh: fetchSavedJobs } = useCollection('/api/jobs/saved', savedJobsFrom);
  const { data: kanbanData, status: boardStatus, refresh: fetchKanban } = useCollection('/api/pipeline/kanban', pipelineFrom);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [initialTab, setInitialTab] = useState<'jd' | 'timeline'>('jd');

  const [isLoadingDetail, setIsLoadingDetail] = useState<boolean>(false);
  const [isImportModalOpen, setIsImportModalOpen] = useState<boolean>(false);
  const [listing, setListing] = useState<Listing | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [dashboardData, setDashboardData] = useState<DashboardSummary | null>(null);
  const [isLoadingDashboard, setIsLoadingDashboard] = useState<boolean>(false);
  const [dashboardError, setDashboardError] = useState<boolean>(false);

  useEffect(() => {
    const syncTab = () => setCurrentTab(tabFromHash());
    window.addEventListener('hashchange', syncTab);
    return () => window.removeEventListener('hashchange', syncTab);
  }, []);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 4000);
  };


  const fetchDashboard = async () => {
    setIsLoadingDashboard(true);
    setDashboardError(false);
    try {
      const res = await fetch('/api/pipeline/dashboard');
      if (!res.ok) throw new Error(`Dashboard request failed: ${res.status}`);
      setDashboardData(await res.json());
    } catch (e) {
      console.error('Failed to fetch dashboard:', e);
      setDashboardError(true);
    } finally {
      setIsLoadingDashboard(false);
    }
  };


  useEffect(() => {
    if (currentTab !== 'dashboard') return;
    let cancelled = false;
    async function loadDashboard() {
      try {
        const res = await fetch('/api/pipeline/dashboard');
        if (!res.ok) throw new Error(`Dashboard request failed: ${res.status}`);
        const data = await res.json();
        if (!cancelled) {
          setDashboardData(data);
          setDashboardError(false);
        }
      } catch (e) {
        console.error('Failed to fetch dashboard:', e);
        if (!cancelled) setDashboardError(true);
      } finally {
        if (!cancelled) setIsLoadingDashboard(false);
      }
    }
    void loadDashboard();
    return () => { cancelled = true; };
  }, [currentTab, timeSettings.timezone]);

  const handleSelectJob = async (jobId: string, tab: 'jd' | 'timeline' = 'jd') => {
    try {
      setIsLoadingDetail(true);
      setSelectedJob(null);
      const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
      if (res.ok) {
        const data = await res.json();
        setInitialTab(tab);
        setSelectedJob(data);
      }
    } catch (e) {
      console.error('Failed to load job details:', e);
    } finally {
      setIsLoadingDetail(false);
    }
  };

  const handleStartApplication = async (jobId: string) => {
    try {
      const res = await fetch(`/api/jobs/${jobId}/start-application`, { method: 'POST' });
      if (res.ok) {
        showToast('Application created in pipeline!');
        fetchKanban();
        setCurrentTab('kanban');
      }
    } catch (e) {
      console.error('Failed to start application:', e);
    }
  };

  const handleDeleteJob = async (jobId: string) => {
    try {
      const res = await fetch(`/api/jobs/${jobId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast('Job deleted successfully');
        setSelectedJob(null);
        await fetchSavedJobs();
        await fetchKanban();
        if (currentTab === 'dashboard') await fetchDashboard();
      } else {
        showToast('Failed to delete job');
      }
    } catch (e) {
      console.error('Failed to delete job:', e);
      showToast('Error deleting job');
    }
  };

  const handleJobImported = async (existingId?: string) => {
    showToast(existingId ? 'Already tracked. Existing record unchanged.' : 'Job saved in DoorKnock.');
    if (existingId) void handleSelectJob(existingId);
    await fetchSavedJobs();
    await fetchKanban();
    changeTab('saved');
  };

  return (
    <div className="min-h-screen bg-ui-page text-ui-primary flex flex-col font-sans selection:bg-ui-fill-amber-500 selection:text-ui-on-action">
      {/* Toast Notification */}
      {toastMessage && (
        <div className="fixed bottom-6 right-6 z-50 bg-ui-fill-amber-600 text-ui-on-action font-medium text-xs px-4 py-3 rounded-xl shadow-2xl flex items-center gap-2 border border-ui-line-amber-400/40 animate-bounce">
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Navbar */}
      <Navbar
        currentTab={currentTab}
        onTabChange={changeTab}
        savedCount={savedJobs?.length}
        kanbanCount={kanbanData?.total_applications}
        onOpenImport={() => setIsImportModalOpen(true)}
      />

      {/* Main Views */}
      <main className="app-main flex-1">
        {currentTab === 'dashboard' ? (
          <DashboardView
            data={dashboardData}
            isLoading={isLoadingDashboard}
            hasError={dashboardError}
            onRetry={fetchDashboard}
            onSelectJob={handleSelectJob}
            onApplicationsChanged={async () => { await Promise.all([fetchDashboard(), fetchKanban(), fetchSavedJobs()]); }}
            onOpenSettings={() => changeTab('settings')}
          />
        ) : currentTab === 'saved' ? (
          <>
          {jobsStatus === 'error' && <CollectionNotice label="saved jobs" stale={savedJobs !== null} retry={fetchSavedJobs} />}
          {(savedJobs !== null || jobsStatus === 'loading') && <SavedJobsView
            onPrepare={row => { setListing(row); setIsImportModalOpen(true); }}
            jobs={savedJobs ?? []}
            onSelectJob={handleSelectJob}
            onStartApplication={handleStartApplication}
            onOpenImport={() => setIsImportModalOpen(true)}
            isLoading={savedJobs === null}
          />}
          </>
        ) : currentTab === 'kanban' ? (
          <>
          {boardStatus === 'error' && <CollectionNotice label="the pipeline" stale={kanbanData !== null} retry={fetchKanban} />}
          {(kanbanData !== null || boardStatus === 'loading') && <KanbanBoard
            stages={kanbanData?.stages ?? {}}
            onSelectJob={handleSelectJob}
            isLoading={kanbanData === null}
          />}
          </>
        ) : (
          <SettingsView />
        )}
      </main>

      {/* Job Details Modal */}
      {selectedJob && (
        <JobDetailModal
          job={selectedJob}
          initialTab={initialTab}
          onClose={() => setSelectedJob(null)}
          onDeleteJob={handleDeleteJob}
          onCadenceUpdate={(updated) => {
            // A long-running rematch may finish after this dialog closed or switched jobs.
            setSelectedJob(current => current?.id === updated.id ? updated : current);
            void fetchSavedJobs();
            void fetchKanban();
            void fetchDashboard();
          }}
          isLoading={isLoadingDetail}
        />
      )}

      {/* Import Job Modal */}
      {isImportModalOpen && <React.Suspense fallback={<div role="status">Loading import…</div>}><ImportJobModal
        listing={listing}
        openRecord={handleSelectJob}
        isOpen={isImportModalOpen}
        onClose={() => { setListing(null); setIsImportModalOpen(false); }}
        onJobImported={handleJobImported}
      /></React.Suspense>}
    </div>
  );
};

export default App;
