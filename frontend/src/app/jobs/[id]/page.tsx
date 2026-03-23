"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Play,
  RefreshCw,
  Users,
  Lightbulb,
  FileText,
  Activity,
  ExternalLink,
  AlertCircle,
  Download,
} from "lucide-react";
import { jobsApi } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { JobStatusBadge } from "@/components/jobs/JobStatusBadge";
import { AgentRunTrace } from "@/components/jobs/AgentRunTrace";
import { ReportCard } from "@/components/reports/ReportCard";
import { PageSpinner } from "@/components/ui/Spinner";
import { formatDate, formatRelativeTime } from "@/lib/utils";
import type { JobFullResponse } from "@/lib/types";

// ── Tab definitions ──────────────────────────────────────────────────────────

type Tab = "overview" | "competitors" | "insights" | "reports" | "workflow";

const TABS: { id: Tab; label: string; icon: React.ElementType }[] = [
  { id: "overview", label: "Overview", icon: Activity },
  { id: "competitors", label: "Competitors", icon: Users },
  { id: "insights", label: "Insights", icon: Lightbulb },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "workflow", label: "Workflow", icon: Activity },
];

// ── Main component ───────────────────────────────────────────────────────────

export default function JobDetailPage() {
  const params = useParams();
  const jobId = params.id as string;

  const [data, setData] = useState<JobFullResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [runLoading, setRunLoading] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const result = await jobsApi.getFull(jobId);
      setData(result);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load job");
    } finally {
      setLoading(false);
    }
  }, [jobId]);

  useEffect(() => {
    load();
  }, [load]);

  // Poll while job is running
  useEffect(() => {
    if (!data) return;
    if (data.job.status !== "running" && data.job.status !== "pending") return;

    const interval = setInterval(load, 3000);
    return () => clearInterval(interval);
  }, [data, load]);

  async function handleRun() {
    setRunLoading(true);
    try {
      await jobsApi.run(jobId);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start workflow");
    } finally {
      setRunLoading(false);
    }
  }

  async function handleDownloadPdf() {
    setPdfLoading(true);
    try {
      const blob = await jobsApi.downloadPdf(jobId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${data?.job.company_name.toLowerCase().replace(/\s+/g, "-") ?? jobId}-competitive-intelligence.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to download PDF");
    } finally {
      setPdfLoading(false);
    }
  }

  if (loading) return <PageSpinner />;
  if (error)
    return (
      <div className="p-8">
        <div className="flex items-center gap-2 text-red-600">
          <AlertCircle size={16} />
          <p className="text-sm">{error}</p>
        </div>
      </div>
    );
  if (!data) return null;

  const { job, target_company, competitors, agent_runs, insights, reports } = data;
  const isRunning = job.status === "running";
  const canRun = job.status === "pending" || job.status === "failed";

  return (
    <div className="p-8 max-w-5xl">
      {/* Back */}
      <Link
        href="/jobs"
        className="mb-6 inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft size={14} />
        Research Jobs
      </Link>

      {/* Header */}
      <div className="mb-6 flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-2xl font-bold text-slate-900 truncate">
              {job.company_name}
            </h1>
            <JobStatusBadge status={job.status} />
          </div>
          <a
            href={job.website}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-sm text-slate-400 hover:text-brand-600"
          >
            <ExternalLink size={12} />
            {job.website}
          </a>
        </div>

        <div className="flex items-center gap-2 flex-shrink-0">
          <Button variant="secondary" size="sm" onClick={load}>
            <RefreshCw size={13} />
            Refresh
          </Button>
          <Button variant="secondary" size="sm" onClick={handleDownloadPdf} loading={pdfLoading}>
            <Download size={13} />
            Download PDF
          </Button>
          {canRun && (
            <Button size="sm" onClick={handleRun} loading={runLoading}>
              <Play size={13} />
              Start Workflow
            </Button>
          )}
          {isRunning && (
            <Badge variant="info" className="flex items-center gap-1.5 px-3 py-1.5">
              <RefreshCw size={11} className="animate-spin" />
              Running
            </Badge>
          )}
        </div>
      </div>

      {/* Error message */}
      {job.error_message && (
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3">
          <AlertCircle size={14} className="mt-0.5 flex-shrink-0 text-red-500" />
          <p className="text-sm text-red-700">{job.error_message}</p>
        </div>
      )}

      {/* Tabs */}
      <div className="mb-6 border-b border-slate-200">
        <nav className="-mb-px flex gap-6">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`flex items-center gap-1.5 border-b-2 pb-3 text-sm font-medium transition-colors ${
                activeTab === id
                  ? "border-brand-600 text-brand-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              <Icon size={14} />
              {label}
              {id === "competitors" && competitors.length > 0 && (
                <span className="ml-1 rounded-full bg-slate-100 px-1.5 text-[10px] text-slate-500">
                  {competitors.length}
                </span>
              )}
              {id === "insights" && insights.length > 0 && (
                <span className="ml-1 rounded-full bg-slate-100 px-1.5 text-[10px] text-slate-500">
                  {insights.length}
                </span>
              )}
              {id === "reports" && reports.length > 0 && (
                <span className="ml-1 rounded-full bg-slate-100 px-1.5 text-[10px] text-slate-500">
                  {reports.length}
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab content */}
      {activeTab === "overview" && (
        <OverviewTab job={job} targetCompany={target_company ?? null} />
      )}
      {activeTab === "competitors" && (
        <CompetitorsTab competitors={competitors} />
      )}
      {activeTab === "insights" && <InsightsTab insights={insights} />}
      {activeTab === "reports" && <ReportsTab reports={reports as any} />}
      {activeTab === "workflow" && <WorkflowTab runs={agent_runs} />}
    </div>
  );
}

// ── Tab components ───────────────────────────────────────────────────────────

function OverviewTab({ job, targetCompany }: any) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <h3 className="text-sm font-semibold text-slate-700">Job Details</h3>
        </CardHeader>
        <CardContent className="space-y-3 pt-4">
          <Row label="Research Goal" value={job.research_goal} />
          {job.notes && <Row label="Notes" value={job.notes} />}
          <Row label="Created" value={formatDate(job.created_at)} />
          <Row label="Last Updated" value={formatRelativeTime(job.updated_at)} />
          <Row label="Job ID" value={job.id} mono />
        </CardContent>
      </Card>

      {targetCompany && (
        <Card>
          <CardHeader>
            <h3 className="text-sm font-semibold text-slate-700">Target Company</h3>
          </CardHeader>
          <CardContent className="pt-4">
            {targetCompany.metrics ? (
              <div className="grid grid-cols-3 gap-3">
                {Object.entries(targetCompany.metrics)
                  .filter(([k]) => k !== "_note")
                  .map(([key, val]) => (
                    <div
                      key={key}
                      className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2.5 text-center"
                    >
                      <p className="text-xs text-slate-500">
                        {key.replace(/_/g, " ")}
                      </p>
                      <p className="mt-1 text-lg font-bold text-slate-900">
                        {String(val)}
                      </p>
                    </div>
                  ))}
              </div>
            ) : (
              <p className="text-sm text-slate-400">
                Metrics will appear after the extraction agent runs.
              </p>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function CompetitorsTab({ competitors }: any) {
  if (competitors.length === 0) {
    return (
      <EmptyState message="No competitors discovered yet. Run the workflow to discover competitors." />
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {competitors.map((c: any) => (
        <Card key={c.id}>
          <CardContent className="py-4">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-medium text-slate-800 truncate">{c.name}</p>
                <a
                  href={c.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-brand-600"
                >
                  <ExternalLink size={10} />
                  {c.website.replace(/^https?:\/\//, "")}
                </a>
                {c.description && (
                  <p className="mt-1.5 text-xs text-slate-500 line-clamp-2">
                    {c.description}
                  </p>
                )}
              </div>
              {c.relevance_score && (
                <Badge
                  variant={
                    c.relevance_score >= 0.9
                      ? "error"
                      : c.relevance_score >= 0.7
                      ? "warning"
                      : c.relevance_score >= 0.5
                      ? "info"
                      : "muted"
                  }
                >
                  {c.relevance_score >= 0.9
                    ? "Direct competitor"
                    : c.relevance_score >= 0.7
                    ? "Strong competitor"
                    : c.relevance_score >= 0.5
                    ? "Adjacent competitor"
                    : "Partial overlap"}
                </Badge>
              )}
            </div>

            {c.metrics && (
              <div className="mt-3 flex flex-wrap gap-2">
                {Object.entries(c.metrics)
                  .filter(([k]) => k !== "_note")
                  .slice(0, 4)
                  .map(([key, val]) => (
                    <div
                      key={key}
                      className="rounded border border-slate-100 bg-slate-50 px-2 py-1 text-center"
                    >
                      <p className="text-[10px] text-slate-400">
                        {key.replace(/_/g, " ")}
                      </p>
                      <p className="text-xs font-bold text-slate-800">
                        {String(val)}
                      </p>
                    </div>
                  ))}
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function InsightsTab({ insights }: any) {
  if (insights.length === 0) {
    return (
      <EmptyState message="No insights extracted yet. Run the analysis agents to surface findings." />
    );
  }

  const severityVariant: Record<string, any> = {
    critical: "error",
    high: "error",
    medium: "warning",
    low: "info",
    info: "muted",
  };

  return (
    <div className="space-y-3">
      {insights.map((insight: any) => (
        <Card key={insight.id}>
          <CardContent className="py-4">
            <div className="flex items-start gap-3">
              <Badge variant={severityVariant[insight.severity]}>
                {insight.severity}
              </Badge>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-slate-800">
                  {insight.title}
                </p>
                <p className="mt-1 text-xs text-slate-600">{insight.summary}</p>
                {insight.evidence && Object.keys(insight.evidence).length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {Object.entries(insight.evidence)
                      .filter(([k]) => k !== "_note")
                      .slice(0, 4)
                      .map(([k, v]) => (
                        <div
                          key={k}
                          className="rounded border border-slate-100 bg-slate-50 px-2 py-1"
                        >
                          <span className="text-[10px] text-slate-400">
                            {k.replace(/_/g, " ")}:{" "}
                          </span>
                          <span className="text-[10px] font-semibold text-slate-700">
                            {String(v)}
                          </span>
                        </div>
                      ))}
                  </div>
                )}
                <Badge variant="muted" className="mt-2">
                  {insight.category}
                </Badge>
              </div>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function ReportsTab({ reports }: any) {
  if (reports.length === 0) {
    return (
      <EmptyState message="No reports generated yet. Complete the workflow to generate all reports." />
    );
  }

  // Show comprehensive report first and expanded by default
  const comprehensive = reports.find((r: any) => r.report_type === "comprehensive");
  const others = reports.filter((r: any) => r.report_type !== "comprehensive");

  return (
    <div className="space-y-4">
      {comprehensive && (
        <ComprehensiveReportView report={comprehensive} />
      )}
      {others.length > 0 && (
        <div>
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Detailed Sub-Reports
          </h3>
          <div className="space-y-3">
            {others.map((report: any) => (
              <ReportCard key={report.id} report={report} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const STAGE_SECTIONS = [
  { key: "icp_definition",      label: "1. Define ICP",                  icon: "👤" },
  { key: "customer_pain",       label: "2. Understand Customer Pain",     icon: "💊" },
  { key: "competitive_analysis",label: "3. Analyze Competitors",          icon: "🔍" },
  { key: "market_gaps",         label: "4. Identify Market Gaps",         icon: "🗺️" },
  { key: "revenue_funnel",      label: "5. Map Revenue Funnel",           icon: "🔧" },
  { key: "bottlenecks",         label: "6. Find Bottlenecks",             icon: "⚠️" },
  { key: "revenue_impact",      label: "7. Quantify Revenue Impact",      icon: "💰" },
  { key: "strategy",            label: "8. Recommend Strategy",           icon: "🎯" },
  { key: "roadmap",             label: "9. Prioritize + Roadmap",         icon: "🗓️" },
];

function ComprehensiveReportView({ report }: any) {
  const [openSection, setOpenSection] = useState<string | null>("icp_definition");
  const content = report.structured_content;

  if (report.status === "generating") {
    return (
      <div className="rounded-xl border border-brand-200 bg-brand-50 px-5 py-4">
        <div className="flex items-center gap-2 text-brand-700">
          <RefreshCw size={14} className="animate-spin" />
          <span className="text-sm font-medium">Generating comprehensive report...</span>
        </div>
      </div>
    );
  }

  if (report.status === "failed") {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 px-5 py-4">
        <p className="text-sm text-red-700">Comprehensive report generation failed: {report.error_message}</p>
      </div>
    );
  }

  if (!content) return null;

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
      {/* Header */}
      <div className="border-b border-slate-100 bg-gradient-to-r from-brand-50 to-white px-5 py-4">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-semibold text-brand-700">
                Comprehensive Report
              </span>
            </div>
            <h2 className="text-lg font-bold text-slate-900">{report.title}</h2>
            {content.total_revenue_opportunity && (
              <p className="mt-1.5 text-sm font-semibold text-green-700">
                Total Opportunity: {content.total_revenue_opportunity}
              </p>
            )}
          </div>
        </div>

        {/* Key findings */}
        {content.key_findings?.length > 0 && (
          <div className="mt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Key Findings</p>
            <ul className="space-y-1">
              {content.key_findings.map((f: string, i: number) => (
                <li key={i} className="flex items-start gap-2 text-xs text-slate-700">
                  <span className="mt-0.5 flex-shrink-0 text-brand-500">•</span>
                  {f}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Narrative */}
        {content.executive_narrative && (
          <div className="mt-4 rounded-lg border border-slate-100 bg-white px-4 py-3">
            <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-400">Executive Summary</p>
            <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-wrap">
              {content.executive_narrative}
            </p>
          </div>
        )}
      </div>

      {/* Accordion sections */}
      <div className="divide-y divide-slate-100">
        {STAGE_SECTIONS.map(({ key, label, icon }) => {
          const sectionData = content[key];
          const hasData = sectionData && (
            Array.isArray(sectionData) ? sectionData.length > 0 : Object.keys(sectionData).length > 0
          );
          const isOpen = openSection === key;

          return (
            <div key={key}>
              <button
                onClick={() => setOpenSection(isOpen ? null : key)}
                className="flex w-full items-center justify-between px-5 py-3.5 text-left hover:bg-slate-50 transition-colors"
              >
                <div className="flex items-center gap-2.5">
                  <span className="text-base">{icon}</span>
                  <span className="text-sm font-semibold text-slate-700">{label}</span>
                  {!hasData && (
                    <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-400">
                      not run
                    </span>
                  )}
                </div>
                <span className="text-slate-400 text-sm">{isOpen ? "▲" : "▼"}</span>
              </button>

              {isOpen && (
                <div className="border-t border-slate-100 bg-slate-50 px-5 py-4">
                  <SectionContent sectionKey={key} data={sectionData} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function SectionContent({ sectionKey, data }: { sectionKey: string; data: any }) {
  if (!data) return <p className="text-xs text-slate-400">No data for this section.</p>;

  // Roadmap: list of prioritized actions
  if (sectionKey === "roadmap" && Array.isArray(data)) {
    return (
      <div className="space-y-2">
        {data.map((action: any, i: number) => (
          <div key={i} className="rounded-lg border border-white bg-white px-3 py-2.5">
            <div className="flex items-start gap-2">
              <span className="mt-0.5 flex-shrink-0 rounded-full bg-brand-100 px-1.5 py-0.5 text-[10px] font-bold text-brand-700">
                #{action.rank ?? i + 1}
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-slate-800">{action.action}</p>
                <p className="mt-0.5 text-xs text-slate-500">{action.rationale}</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {action.estimated_impact && (
                    <span className="rounded border border-green-200 bg-green-50 px-1.5 py-0.5 text-[10px] font-medium text-green-700">
                      {action.estimated_impact}
                    </span>
                  )}
                  {action.effort && (
                    <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${
                      action.effort === "low" ? "border-blue-200 bg-blue-50 text-blue-700" :
                      action.effort === "high" ? "border-red-200 bg-red-50 text-red-700" :
                      "border-amber-200 bg-amber-50 text-amber-700"
                    }`}>
                      {action.effort} effort
                    </span>
                  )}
                  {action.timeframe && (
                    <span className="rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                      {action.timeframe}
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  // Bottlenecks: list of bottleneck objects
  if (sectionKey === "bottlenecks" && Array.isArray(data)) {
    return (
      <div className="space-y-2">
        {data.filter(Boolean).map((b: any, i: number) => (
          <div key={i} className="rounded-lg border border-white bg-white px-3 py-2.5">
            <div className="flex items-center gap-1.5 mb-1">
              <span className={`text-xs font-bold ${i === 0 ? "text-red-600" : "text-amber-600"}`}>
                {i === 0 ? "PRIMARY" : `#${i + 1}`}
              </span>
            </div>
            <KeyValueDisplay data={b} />
          </div>
        ))}
      </div>
    );
  }

  // Market gaps: list of strings
  if (sectionKey === "market_gaps" && Array.isArray(data)) {
    return (
      <ul className="space-y-1.5">
        {data.map((gap: string, i: number) => (
          <li key={i} className="flex items-start gap-2 text-sm text-slate-700">
            <span className="mt-1 flex-shrink-0 h-1.5 w-1.5 rounded-full bg-brand-500" />
            {gap}
          </li>
        ))}
      </ul>
    );
  }

  // Default: render as key-value pairs
  if (typeof data === "object" && !Array.isArray(data)) {
    return <KeyValueDisplay data={data} />;
  }

  return <p className="text-sm text-slate-700">{JSON.stringify(data, null, 2)}</p>;
}

function KeyValueDisplay({ data }: { data: Record<string, any> }) {
  return (
    <div className="space-y-2">
      {Object.entries(data).map(([key, value]) => {
        if (value === null || value === undefined) return null;
        const label = key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
        return (
          <div key={key}>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">{label}</p>
            {Array.isArray(value) ? (
              <ul className="mt-0.5 space-y-0.5">
                {value.map((item: any, i: number) => (
                  <li key={i} className="flex items-start gap-1.5 text-xs text-slate-700">
                    <span className="mt-1 flex-shrink-0 h-1 w-1 rounded-full bg-slate-400" />
                    {typeof item === "object" ? JSON.stringify(item) : String(item)}
                  </li>
                ))}
              </ul>
            ) : typeof value === "object" ? (
              <div className="mt-1 rounded bg-white border border-slate-100 px-2 py-1.5">
                <KeyValueDisplay data={value} />
              </div>
            ) : (
              <p className="mt-0.5 text-sm text-slate-700">{String(value)}</p>
            )}
          </div>
        );
      })}
    </div>
  );
}

function WorkflowTab({ runs }: any) {
  return (
    <div>
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-slate-700">
          Agent Execution Trace
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Real-time view of each agent in the research workflow
        </p>
      </div>
      <AgentRunTrace runs={runs} />
    </div>
  );
}

// ── Shared helpers ────────────────────────────────────────────────────────────

function Row({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex gap-4">
      <p className="w-32 flex-shrink-0 text-xs font-medium text-slate-400">
        {label}
      </p>
      <p className={`text-sm text-slate-700 ${mono ? "font-mono text-xs" : ""}`}>
        {value}
      </p>
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex h-40 items-center justify-center rounded-xl border border-dashed border-slate-200">
      <p className="text-sm text-slate-400 text-center px-4">{message}</p>
    </div>
  );
}
