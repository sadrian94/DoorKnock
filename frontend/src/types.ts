export interface Job {
  id: string;
  source: string;
  source_job_id?: string | null;
  title: string;
  company: string;
  company_url?: string;
  location?: string;
  workplace_type?: string;
  salary_min?: number;
  salary_max?: number;
  salary_currency?: string;
  salary_interval?: string;
  job_url?: string;
  application_url?: string;
  job_description?: string;
  job_brief?: string;
  suitability_score?: number;
  suitability_reason?: string;
  analysis_json?: string;
  company_recon_json?: string | null;
  company_recon?: CompanyReconData | null;
  company_recon_status?: 'pending' | 'running' | 'completed' | 'failed' | null;
  status: string;
  created_at: string;
  updated_at: string;
  contact_count?: number;
  artifact_count?: number;
  application_stage?: string;
  contacts?: Contact[];
  artifacts?: any[];
  timeline?: TimelineEvent[];
  deleted_timeline?: TimelineEvent[];
  application?: any;
  next_action?: NextAction;
}

export interface Contact {
  id: string;
  job_id: string;
  name: string;
  role_title: string;
  contact_type: string;
  linkedin_url?: string;
  email?: string;
  notes?: string;
  created_at: string;
  messages?: OutreachMessage[];
}

export interface OutreachMessage {
  id: string;
  contact_id: string;
  channel: string;
  archetype: string;
  subject?: string;
  body: string;
  status: string;
  sent_at?: string;
  created_at: string;
}

export interface TimelineEvent {
  submission?: {
    documents: Partial<Record<'resume' | 'cover_letter', { version: string; filename?: string; sha256?: string }>>;
    posting_at_recording: { company: string; title: string; job_description: string | null; suitability_score: number | null };
  } | null;
  id: string;
  application_id: string;
  event_type: string;
  from_stage?: string;
  to_stage?: string;
  title: string;
  description?: string;
  occurred_at: string;
}

export interface PlannedAction {
  kind: NextAction['kind'];
  label: string;
  date: string | null;
  condition: string;
}

export interface NextAction {
  postponement_count?: number;
  status_check_count?: number;
  days_without_progress?: number;
  status_review_required?: boolean;
  current_stage?: string;
  interview?: { event_id: string; stage: string | null; date: string; starts_at: string | null; recorded_on: string };
  upcoming_actions?: PlannedAction[];
  application_id: string;
  job_id: string;
  title: string;
  company: string;
  kind: 'followup' | 'status_check' | 'record_review' | 'interview' | 'interview_review' | 'thank_you' | 'assessment' | 'paused' | 'closed';
  label: string;
  date: string | null;
  due_date: string | null;
  state: 'due' | 'waiting' | 'paused' | 'closed';
  reason: string;
  basis: string;
  followup_count: number;
}

export interface KanbanCard {
  next_action?: NextAction;
  application_id: string;
  job_id: string;
  title: string;
  company: string;
  location?: string;
  workplace_type?: string;
  current_stage: string;
  outcome?: string;
  applied_date?: string;
  next_followup_date?: string;
  followup_count: number;
  suitability_score?: number;
  analysis_json?: string;
  job_url?: string;
  contact_count: number;
  message_count: number;
  updated_at: string;
}

export interface KanbanBoardResponse {
  stages: Record<string, KanbanCard[]>;
  total_applications: number;
}

export type ApplicationCohortRange = '30d' | '90d' | 'all';

export interface ApplicationCohort {
  start_date: string | null;
  applications: number;
  with_interview: number;
  with_completed_interview: number;
  with_offer: number;
  with_rejection: number;
  median_days_to_interview: number | null;
}

export interface OutcomeWindow {
  applications: number;
  first_date: string | null;
  last_date: string | null;
  pending: number;
  missing_dates: number;
  interview: number;
  completed: number;
  reply: number;
  rejection: number;
  resumes: {
    kind: 'published' | 'external' | 'none' | 'unknown';
    fingerprint: string | null;
    interviews: number;
    jobs: { job_id: string; version: string | null; interview: boolean }[];
  }[];
}

export interface PostingFacts {
  published_on?: string;
  verified_open_on?: string;
  industry?: string;
  minimum_usd?: number;
  period?: 'hour' | 'year';
}

export interface SkillDemand {
  postings: number;
  covered: number;
  skills: { key: string; label: string; job_ids: string[]; aliases?: string[] }[];
}

export interface ShortlistRole {
  facts?: PostingFacts;
  imported_on?: string | null;
  location?: string | null;
  workplace?: string | null;
  job_id: string;
  title: string;
  company: string;
  fit: number | null;
  issues: ('previous_submission' | 'check_history' | 'shared_link' | 'dealbreaker' | 'high_risk' | 'invalid_analysis' | 'check_link' | 'missing_fit')[];
  missing: ('location' | 'pay')[];
}

export interface ScoreBreakdown {
  bands: Record<string, { applications: number; interviews: number }>;
  pending: number;
  current_score_fallback: number;
}

export interface RecordReviewItem {
  application_id: string;
  job_id: string;
  company: string;
  title: string;
  stage: string;
  outcome: string | null;
  status: string;
  issues: string[];
  closed_on: string | null;
  can_archive: boolean;
  application_version: string;
  job_version: string;
}

export interface ApplicationAnalytics {
  outcome_window?: OutcomeWindow;
  score_by_range?: Record<ApplicationCohortRange, { to_date: ScoreBreakdown; first_month: ScoreBreakdown }>;
  record_reviews?: RecordReviewItem[];
  archive_undo?: {
    batch_id: string; batch_size: number; repaired_at: string;
    items: { company: string; title: string; previous_status: string }[];
  } | null;
  through_date: string;
  cohorts: Record<ApplicationCohortRange, ApplicationCohort>;
  records: ApplicationAnalyticsRecord[];
  records_without_valid_applied_date: number;
  dated_records_with_unverified_milestones: number;
}

export type ApplicationMilestone = 'interview' | 'completed' | 'offer' | 'reply' | 'rejection';

export interface ApplicationAnalyticsRecord {
  job_id: string;
  company: string;
  title: string;
  applied_date: string;
  milestones: Partial<Record<ApplicationMilestone, string>>;
}

export type PlanStep = Pick<NextAction, 'job_id' | 'company' | 'title'> & { action: string } & (
  | { kind: 'saved'; fit: number; missing: ShortlistRole['missing'] }
  | { kind: NextAction['kind']; date: string | null; deadline: string | null; starts_at: string | null }
);

export interface DashboardSummary {
  daily_plan?: { day: string; steps: PlanStep[]; remaining: number };
  shortlist?: { ranked: ShortlistRole[]; review: ShortlistRole[]; demand?: SkillDemand };
  saved_jobs: number;
  submitted: number;
  active: number;
  followups_due: number;
  status_checks_due: number;
  stage_counts: Record<string, number>;
  weekly_applications: { week_start: string; count: number }[];
  analytics: ApplicationAnalytics;
  attention_items: NextAction[];
  scheduled_items?: NextAction[];
}

export interface TriageResult {
  decision: "STRONG_KNOCK" | "SELECTIVE_APPLY" | "HIGH_RISK_LOW_ROI" | "HARD_PASS";
  dealbreakers_detected: string[];
  strategic_thesis: string;
}

export interface EmployerMandate {
  role_archetype?: string;
  acute_operational_frictions: string[];
  immediate_value_hook: string;
}

export interface GapAndMitigation {
  gap: string;
  severity: string;
  compensating_evidence: string;
}

export interface JobAnalysisResult {
  excerpt_used?: boolean;
  title: string;
  company: string;
  company_url?: string;
  location?: string;
  workplace_type?: string;
  salary_min?: number;
  salary_max?: number;
  salary_currency?: string;
  salary_interval?: string;
  job_brief?: string;
  technical_skills_required?: string[];
  suitability_score?: number;
  suitability_reason?: string;
  triage?: TriageResult;
  employer_mandate?: EmployerMandate;
  gaps_and_mitigation?: GapAndMitigation[];
  technical_fit_score?: number;
  domain_fit_score?: number;
  eligibility_fit_score?: number;
  key_strengths?: string[];
  gaps_or_risks?: string[];
  employer_pain_points?: string[];
  source_url?: string;
  raw_text?: string;
}

export interface DocumentVersion {
  version: string;
  filename: string;
  size_bytes: number;
  updated_at: string;
  file_path: string;
  download_filename?: string;
}

export interface DocumentTypeInfo {
  available: boolean;
  latest_version: string | null;
  download_filename?: string | null;
  versions: DocumentVersion[];
}

export interface JobDocumentsInfo {
  job_id: string;
  has_documents: boolean;
  application_dir: string | null;
  resume: DocumentTypeInfo;
  cover_letter: DocumentTypeInfo;
}

export interface CompanyReconData {
  company_name: string;
  business_model?: {
    revenue_engine?: string;
    target_customers?: string;
    value_proposition?: string;
    macro_challenges?: string;
  };
  company_stage?: {
    scale_and_momentum?: string;
    funding_or_tier?: string;
    market_standing?: string;
  };
  department_intel?: {
    team_name?: string;
    team_charter?: string;
    role_archetype?: string;
    hiring_manager_profile?: string;
    manager_core_pressure?: string;
  };
  strategic_positioning_for_candidate?: {
    tailor_summary_angle?: string;
    cover_letter_hook_angle?: string;
  };
  researched_at?: string;
}

