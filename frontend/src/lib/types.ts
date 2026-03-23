/**
 * Frontend type definitions — mirror the backend Pydantic schemas.
 * Keep in sync with backend/app/schemas/*.py
 */

// ── Enums ──────────────────────────────────────────────────────────────────────

export type JobStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export type ReportType =
  | "comprehensive"
  | "executive_summary"
  | "competitive_intelligence"
  | "icp_report"
  | "gtm_revenue_audit"
  | "conversion_architecture"
  | "strategic_roadmap";

// ── Pipeline stage configuration ───────────────────────────────────────────────

export type PipelineStage =
  | "define_icp"
  | "customer_pain"
  | "competitor_analysis"
  | "market_gaps"
  | "revenue_funnel"
  | "bottlenecks"
  | "revenue_impact"
  | "recommend_strategy";

export interface PipelineStageConfig {
  id: PipelineStage;
  label: string;
  description: string;
  icon: string;
}

export const PIPELINE_STAGES: PipelineStageConfig[] = [
  { id: "define_icp",          label: "Define ICP",               description: "Identify ideal customer profile, firmographics, and psychographics", icon: "👤" },
  { id: "customer_pain",       label: "Understand Customer Pain",  description: "Uncover pain points addressed and missed vs. competitors", icon: "💊" },
  { id: "competitor_analysis", label: "Analyze Competitors",       description: "Map competitive positioning, messaging gaps, and differentiation", icon: "🔍" },
  { id: "market_gaps",         label: "Identify Market Gaps",      description: "Find underserved segments and opportunities no competitor owns", icon: "🗺️" },
  { id: "revenue_funnel",      label: "Map Revenue Funnel",        description: "Stage-by-stage funnel audit from awareness to close", icon: "🔧" },
  { id: "bottlenecks",         label: "Find Bottlenecks",          description: "Apply Theory of Constraints to find the #1 growth limiter", icon: "⚠️" },
  { id: "revenue_impact",      label: "Quantify Revenue Impact",   description: "Dollar-value each gap and prioritize by ROI", icon: "💰" },
  { id: "recommend_strategy",  label: "Recommend Strategy",        description: "Synthesize findings into a positioning and GTM strategy", icon: "🎯" },
];

export type ReportStatus = "generating" | "ready" | "failed";

export type AgentRunStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "skipped";

export type InsightCategory =
  | "messaging"
  | "icp"
  | "positioning"
  | "cta"
  | "conversion"
  | "gtm"
  | "trust"
  | "services"
  | "competitive_gap"
  | "opportunity"
  | "risk"
  | "other";

export type InsightSeverity = "info" | "low" | "medium" | "high" | "critical";

// ── Core entities ──────────────────────────────────────────────────────────────

export interface ResearchJob {
  id: string;
  company_name: string;
  website: string;
  research_goal: string;
  notes?: string | null;
  status: JobStatus;
  error_message?: string | null;
  pipeline_id?: string | null;
  enabled_stages?: string[] | null;
  created_at: string;
  updated_at: string;
}

export interface TargetCompany {
  id: string;
  job_id: string;
  name: string;
  website: string;
  industry?: string | null;
  description?: string | null;
  messaging?: Record<string, unknown> | null;
  services?: Record<string, unknown> | null;
  icp_signals?: Record<string, unknown> | null;
  cta_strategy?: Record<string, unknown> | null;
  site_hierarchy?: Record<string, unknown> | null;
  trust_signals?: Record<string, unknown> | null;
  lead_capture_patterns?: Record<string, unknown> | null;
  positioning?: Record<string, unknown> | null;
  partnerships?: Record<string, unknown> | null;
  metrics?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface Competitor {
  id: string;
  job_id: string;
  name: string;
  website: string;
  industry?: string | null;
  description?: string | null;
  relevance_score?: number | null;
  discovery_source?: string | null;
  messaging?: Record<string, unknown> | null;
  services?: Record<string, unknown> | null;
  icp_signals?: Record<string, unknown> | null;
  cta_strategy?: Record<string, unknown> | null;
  site_hierarchy?: Record<string, unknown> | null;
  trust_signals?: Record<string, unknown> | null;
  lead_capture_patterns?: Record<string, unknown> | null;
  positioning?: Record<string, unknown> | null;
  partnerships?: Record<string, unknown> | null;
  metrics?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface AgentRun {
  id: string;
  job_id: string;
  agent_name: string;
  agent_version: string;
  status: AgentRunStatus;
  started_at?: string | null;
  completed_at?: string | null;
  duration_seconds?: number | null;
  llm_provider?: string | null;
  llm_model?: string | null;
  input_summary?: string | null;
  output?: Record<string, unknown> | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExtractedInsight {
  id: string;
  job_id: string;
  agent_run_id?: string | null;
  category: InsightCategory;
  severity: InsightSeverity;
  title: string;
  summary: string;
  evidence?: Record<string, unknown> | null;
  supporting_quote?: string | null;
  source_url?: string | null;
  confidence?: number | null;
  created_at: string;
  updated_at: string;
}

export interface Report {
  id: string;
  job_id: string;
  report_type: ReportType;
  title: string;
  status: ReportStatus;
  executive_summary?: string | null;
  structured_content?: Record<string, unknown> | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

// ── API response shapes ────────────────────────────────────────────────────────

export interface JobListResponse {
  items: ResearchJob[];
  total: number;
  page: number;
  page_size: number;
}

export interface JobFullResponse {
  job: ResearchJob;
  target_company?: TargetCompany | null;
  competitors: Competitor[];
  agent_runs: AgentRun[];
  insights: ExtractedInsight[];
  reports: Partial<Report>[];
}

export interface ReportListResponse {
  items: Report[];
  total: number;
}

// ── Form types ─────────────────────────────────────────────────────────────────

export interface CreateJobForm {
  company_name: string;
  website: string;
  research_goal: string;
  notes?: string;
  enabled_stages?: string[] | null;
}

// ── UI helpers ─────────────────────────────────────────────────────────────────

export const REPORT_TYPE_LABELS: Record<ReportType, string> = {
  comprehensive: "Comprehensive Strategy Report",
  executive_summary: "Executive Summary",
  competitive_intelligence: "Competitive Intelligence",
  icp_report: "ICP Analysis",
  gtm_revenue_audit: "GTM & Revenue Audit",
  conversion_architecture: "Conversion Architecture",
  strategic_roadmap: "Strategic Roadmap",
};

export const JOB_STATUS_LABELS: Record<JobStatus, string> = {
  pending: "Pending",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};
