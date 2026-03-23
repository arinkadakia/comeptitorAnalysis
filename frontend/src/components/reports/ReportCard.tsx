"use client";

import { useState } from "react";
import {
  FileText, ChevronDown, ChevronRight, AlertCircle, Loader2,
  TrendingUp, Target, Zap, Map, Users, BarChart2, CheckCircle2,
  ArrowRight, DollarSign,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/Badge";
import { REPORT_TYPE_LABELS } from "@/lib/types";
import type { Report } from "@/lib/types";

const REPORT_ICONS: Record<string, React.ElementType> = {
  executive_summary: BarChart2,
  competitive_intelligence: Target,
  icp_report: Users,
  gtm_revenue_audit: DollarSign,
  conversion_architecture: Zap,
  strategic_roadmap: Map,
};

interface ReportCardProps {
  report: Report;
}

export function ReportCard({ report }: ReportCardProps) {
  const [expanded, setExpanded] = useState(false);

  const isReady = report.status === "ready";
  const isFailed = report.status === "failed";
  const isGenerating = report.status === "generating";
  const Icon = REPORT_ICONS[report.report_type] || FileText;
  const content = report.structured_content as Record<string, any> | null;

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
      {/* Header */}
      <button
        onClick={() => isReady && setExpanded((v) => !v)}
        disabled={!isReady}
        className={cn(
          "flex w-full items-center gap-3 px-5 py-4 text-left transition-colors",
          isReady && "hover:bg-slate-50 cursor-pointer",
          !isReady && "cursor-default"
        )}
      >
        <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg bg-brand-50">
          <Icon size={15} className="text-brand-600" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-slate-800">
              {REPORT_TYPE_LABELS[report.report_type] || report.report_type}
            </h3>
            {isReady && <Badge variant="success">Ready</Badge>}
            {isGenerating && (
              <Badge variant="info">
                <Loader2 size={10} className="animate-spin mr-1" />
                Generating
              </Badge>
            )}
            {isFailed && <Badge variant="error">Failed</Badge>}
          </div>
          {content?.key_findings?.[0] && (
            <p className="mt-0.5 text-xs text-slate-500 line-clamp-1">
              {content.key_findings[0]}
            </p>
          )}
        </div>
        {isReady && (
          <div className="flex-shrink-0 text-slate-400">
            {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </div>
        )}
      </button>

      {/* Expanded content */}
      {expanded && isReady && content && (
        <div className="border-t border-slate-100">
          <ReportBody reportType={report.report_type} content={content} />
        </div>
      )}

      {/* Failed state */}
      {isFailed && report.error_message && (
        <div className="flex items-start gap-2 border-t border-red-100 bg-red-50 px-5 py-3">
          <AlertCircle size={14} className="mt-0.5 flex-shrink-0 text-red-500" />
          <p className="text-xs text-red-700">{report.error_message}</p>
        </div>
      )}
    </div>
  );
}

// ── Report body renderer ──────────────────────────────────────────────────────

function ReportBody({ reportType, content }: { reportType: string; content: Record<string, any> }) {
  return (
    <div className="divide-y divide-slate-100">
      {/* Key Findings always shown first */}
      {content.key_findings?.length > 0 && (
        <Section title="Key Findings">
          <ul className="space-y-2">
            {content.key_findings.map((f: string, i: number) => (
              <li key={i} className="flex gap-2 text-sm text-slate-700">
                <CheckCircle2 size={14} className="mt-0.5 flex-shrink-0 text-brand-500" />
                {f}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* Report-type specific sections */}
      {reportType === "executive_summary" && <ExecutiveSummaryBody content={content} />}
      {reportType === "competitive_intelligence" && <CompIntelBody content={content} />}
      {reportType === "icp_report" && <ICPBody content={content} />}
      {reportType === "gtm_revenue_audit" && <GTMBody content={content} />}
      {reportType === "conversion_architecture" && <ConversionBody content={content} />}
      {reportType === "strategic_roadmap" && <RoadmapBody content={content} />}

      {/* Recommendations always at the bottom */}
      {content.recommendations?.length > 0 && (
        <Section title="Recommendations">
          <div className="space-y-2.5">
            {content.recommendations.map((rec: any, i: number) => (
              <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 px-4 py-3">
                <div className="flex items-start gap-2.5">
                  <Badge variant={rec.priority === "high" || rec.priority === "immediate" || rec.priority === "critical" ? "error" : rec.priority === "medium" ? "warning" : "muted"}>
                    {rec.priority}
                  </Badge>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-slate-800">{rec.action}</p>
                    {rec.rationale && <p className="mt-0.5 text-xs text-slate-500">{rec.rationale}</p>}
                    <div className="mt-1.5 flex flex-wrap gap-3">
                      {rec.impact && (
                        <span className="text-xs font-semibold text-emerald-600 flex items-center gap-1">
                          <TrendingUp size={10} />
                          {rec.impact}
                        </span>
                      )}
                      {rec.timeframe && (
                        <span className="text-xs text-slate-400">{rec.timeframe}</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}

// ── Executive Summary body ────────────────────────────────────────────────────

function ExecutiveSummaryBody({ content }: { content: Record<string, any> }) {
  return (
    <>
      {content.situation && (
        <Section title="Situation">
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{content.situation}</p>
        </Section>
      )}
      {content.opportunity && (
        <Section title="Opportunity">
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{content.opportunity}</p>
        </Section>
      )}
      {content.expected_outcomes?.length > 0 && (
        <Section title="Expected Outcomes">
          <div className="grid gap-2 sm:grid-cols-2">
            {content.expected_outcomes.map((o: string, i: number) => (
              <div key={i} className="flex items-start gap-2 rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2">
                <TrendingUp size={12} className="mt-0.5 flex-shrink-0 text-emerald-600" />
                <p className="text-xs text-emerald-800">{o}</p>
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.metrics_snapshot?.length > 0 && (
        <Section title="Metrics Snapshot">
          <MetricsTable metrics={content.metrics_snapshot} />
        </Section>
      )}
      {content.risk_summary && (
        <Section title="Risk of Inaction">
          <div className="rounded-lg border border-red-100 bg-red-50 px-4 py-3">
            <p className="text-sm text-red-800">{content.risk_summary}</p>
          </div>
        </Section>
      )}
    </>
  );
}

// ── Competitive Intelligence body ─────────────────────────────────────────────

function CompIntelBody({ content }: { content: Record<string, any> }) {
  return (
    <>
      {content.sections?.length > 0 && content.sections.map((s: any, i: number) => (
        <Section key={i} title={s.title}>
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{s.content}</p>
        </Section>
      ))}
      {content.competitor_profiles?.length > 0 && (
        <Section title="Competitor Profiles">
          <div className="space-y-3">
            {content.competitor_profiles.map((c: any, i: number) => (
              <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 px-4 py-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-slate-800">{c.name}</p>
                    <a href={c.website} target="_blank" rel="noopener noreferrer" className="text-xs text-brand-500 hover:underline">
                      {c.website?.replace(/^https?:\/\//, "")}
                    </a>
                    {c.positioning && <p className="mt-1 text-xs text-slate-600">{c.positioning}</p>}
                  </div>
                  {c.primary_cta && <Badge variant="info">{c.primary_cta}</Badge>}
                </div>
                {c.key_differentiators?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {c.key_differentiators.map((d: string, j: number) => (
                      <span key={j} className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[10px] text-slate-600">{d}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.market_gaps?.length > 0 && (
        <Section title="Market Gaps">
          <ul className="space-y-1.5">
            {content.market_gaps.map((gap: string, i: number) => (
              <li key={i} className="flex gap-2 text-sm text-slate-700">
                <ArrowRight size={12} className="mt-0.5 flex-shrink-0 text-amber-500" />
                {gap}
              </li>
            ))}
          </ul>
        </Section>
      )}
      {content.comparison_matrix?.length > 0 && (
        <Section title="Comparison Matrix">
          <MetricsTable metrics={content.comparison_matrix} />
        </Section>
      )}
    </>
  );
}

// ── ICP body ──────────────────────────────────────────────────────────────────

function ICPBody({ content }: { content: Record<string, any> }) {
  return (
    <>
      {content.sections?.length > 0 && content.sections.map((s: any, i: number) => (
        <Section key={i} title={s.title}>
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{s.content}</p>
        </Section>
      ))}
      {content.recommended_icp && Object.keys(content.recommended_icp).length > 0 && (
        <Section title="Recommended ICP">
          <div className="grid gap-2 sm:grid-cols-2">
            {Object.entries(content.recommended_icp).map(([k, v]) => (
              <div key={k} className="rounded-lg border border-brand-100 bg-brand-50 px-3 py-2">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-brand-400">{k.replace(/_/g, " ")}</p>
                <p className="mt-0.5 text-xs text-brand-800">{Array.isArray(v) ? v.join(", ") : String(v)}</p>
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.buyer_personas?.length > 0 && (
        <Section title="Buyer Personas">
          <div className="space-y-3">
            {content.buyer_personas.map((p: any, i: number) => (
              <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 px-4 py-3">
                <div className="flex items-center gap-2 mb-2">
                  <div className="h-7 w-7 rounded-full bg-brand-100 flex items-center justify-center">
                    <Users size={12} className="text-brand-600" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-800">{p.name}</p>
                    <p className="text-xs text-slate-500">{p.role}</p>
                  </div>
                </div>
                {p.pain_points?.length > 0 && (
                  <div className="mb-1.5">
                    <p className="text-[10px] font-semibold uppercase text-slate-400 mb-1">Pain Points</p>
                    <div className="flex flex-wrap gap-1">
                      {p.pain_points.map((pp: string, j: number) => (
                        <span key={j} className="rounded bg-red-50 border border-red-100 px-2 py-0.5 text-[10px] text-red-700">{pp}</span>
                      ))}
                    </div>
                  </div>
                )}
                {p.goals?.length > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase text-slate-400 mb-1">Goals</p>
                    <div className="flex flex-wrap gap-1">
                      {p.goals.map((g: string, j: number) => (
                        <span key={j} className="rounded bg-emerald-50 border border-emerald-100 px-2 py-0.5 text-[10px] text-emerald-700">{g}</span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.icp_gaps?.length > 0 && (
        <Section title="ICP Gaps">
          <ul className="space-y-1.5">
            {content.icp_gaps.map((gap: string, i: number) => (
              <li key={i} className="flex gap-2 text-sm text-slate-700">
                <span className="mt-0.5 text-red-400 flex-shrink-0">◆</span>
                {gap}
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}

// ── GTM body ──────────────────────────────────────────────────────────────────

function GTMBody({ content }: { content: Record<string, any> }) {
  return (
    <>
      {content.current_gtm_assessment && (
        <Section title="Current GTM Assessment">
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{content.current_gtm_assessment}</p>
        </Section>
      )}
      {content.revenue_levers?.length > 0 && (
        <Section title="Revenue Levers">
          <div className="space-y-2.5">
            {content.revenue_levers.map((lever: any, i: number) => (
              <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 px-4 py-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <Badge variant={lever.priority === "high" ? "error" : lever.priority === "medium" ? "warning" : "muted"}>
                        {lever.priority}
                      </Badge>
                      <p className="text-sm font-semibold text-slate-800">{lever.lever}</p>
                    </div>
                    {lever.current_state && <p className="text-xs text-slate-500">Now: {lever.current_state}</p>}
                    {lever.recommended_change && <p className="text-xs text-slate-700 mt-0.5">→ {lever.recommended_change}</p>}
                  </div>
                  {lever.estimated_impact && (
                    <div className="flex-shrink-0 text-right">
                      <span className="text-xs font-semibold text-emerald-600 flex items-center gap-1">
                        <TrendingUp size={10} />
                        {lever.estimated_impact}
                      </span>
                      {lever.effort && <p className="text-[10px] text-slate-400">{lever.effort} effort</p>}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.sections?.length > 0 && content.sections.slice(1).map((s: any, i: number) => (
        <Section key={i} title={s.title}>
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{s.content}</p>
        </Section>
      ))}
      {content.comparison_matrix?.length > 0 && (
        <Section title="Benchmark Comparison">
          <MetricsTable metrics={content.comparison_matrix} />
        </Section>
      )}
    </>
  );
}

// ── Conversion Architecture body ──────────────────────────────────────────────

function ConversionBody({ content }: { content: Record<string, any> }) {
  return (
    <>
      {content.sections?.length > 0 && content.sections.map((s: any, i: number) => (
        <Section key={i} title={s.title}>
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{s.content}</p>
        </Section>
      ))}
      {content.wireframe_notes?.length > 0 && (
        <Section title="Page-Level Recommendations">
          <div className="space-y-3">
            {content.wireframe_notes.map((wf: any, i: number) => (
              <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 px-4 py-3">
                <div className="flex items-center justify-between mb-2">
                  <p className="text-sm font-semibold text-slate-800">{wf.page}</p>
                  {wf.priority_cta && (
                    <Badge variant="info">CTA: {wf.priority_cta}</Badge>
                  )}
                </div>
                {wf.current_issues?.length > 0 && (
                  <div className="mb-2">
                    <p className="text-[10px] font-semibold uppercase text-slate-400 mb-1">Current Issues</p>
                    <ul className="space-y-0.5">
                      {wf.current_issues.map((issue: string, j: number) => (
                        <li key={j} className="text-xs text-red-600 flex gap-1.5">
                          <span className="flex-shrink-0">✗</span>{issue}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {wf.recommended_changes?.length > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase text-slate-400 mb-1">Recommended Changes</p>
                    <ul className="space-y-0.5">
                      {wf.recommended_changes.map((change: string, j: number) => (
                        <li key={j} className="text-xs text-emerald-700 flex gap-1.5">
                          <span className="flex-shrink-0">✓</span>{change}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {wf.expected_conversion_lift && (
                  <p className="mt-2 text-xs font-semibold text-emerald-600 flex items-center gap-1">
                    <TrendingUp size={10} />
                    Expected lift: {wf.expected_conversion_lift}
                  </p>
                )}
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.comparison_matrix?.length > 0 && (
        <Section title="Conversion Benchmarks">
          <MetricsTable metrics={content.comparison_matrix} />
        </Section>
      )}
    </>
  );
}

// ── Strategic Roadmap body ────────────────────────────────────────────────────

function RoadmapBody({ content }: { content: Record<string, any> }) {
  return (
    <>
      {content.sections?.[0] && (
        <Section title="Executive Overview">
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{content.sections[0].content}</p>
        </Section>
      )}
      {content.phases?.length > 0 && (
        <Section title="Implementation Phases">
          <div className="space-y-3">
            {content.phases.map((phase: any, i: number) => (
              <div key={i} className="rounded-lg border border-slate-100 overflow-hidden">
                <div className="flex items-center gap-3 bg-slate-50 px-4 py-2.5 border-b border-slate-100">
                  <div className="h-6 w-6 rounded-full bg-brand-600 flex items-center justify-center text-[10px] font-bold text-white flex-shrink-0">
                    {i + 1}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-semibold text-slate-800">{phase.name}</p>
                  </div>
                  <Badge variant="muted">{phase.timeframe}</Badge>
                </div>
                <div className="px-4 py-3">
                  <p className="text-xs text-slate-600 mb-2">{phase.description}</p>
                  {phase.deliverables?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mb-2">
                      {phase.deliverables.map((d: string, j: number) => (
                        <span key={j} className="rounded bg-brand-50 border border-brand-100 px-2 py-0.5 text-[10px] text-brand-700">{d}</span>
                      ))}
                    </div>
                  )}
                  {phase.revenue_target && (
                    <p className="text-xs font-semibold text-emerald-600 flex items-center gap-1">
                      <TrendingUp size={10} />
                      {phase.revenue_target}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}
      {content.success_framework && (
        <Section title="Success Framework">
          <div className="space-y-2">
            {content.success_framework.north_star_metric && (
              <div className="rounded-lg border border-brand-100 bg-brand-50 px-4 py-2.5">
                <p className="text-[10px] font-semibold uppercase text-brand-400 mb-0.5">North Star Metric</p>
                <p className="text-sm font-semibold text-brand-800">{content.success_framework.north_star_metric}</p>
              </div>
            )}
            <div className="grid gap-2 sm:grid-cols-2">
              {content.success_framework.leading_indicators?.length > 0 && (
                <div>
                  <p className="text-[10px] font-semibold uppercase text-slate-400 mb-1">Leading Indicators</p>
                  <ul className="space-y-0.5">
                    {content.success_framework.leading_indicators.map((li: string, i: number) => (
                      <li key={i} className="text-xs text-slate-700 flex gap-1.5"><span className="text-brand-400">→</span>{li}</li>
                    ))}
                  </ul>
                </div>
              )}
              {content.success_framework.lagging_indicators?.length > 0 && (
                <div>
                  <p className="text-[10px] font-semibold uppercase text-slate-400 mb-1">Lagging Indicators</p>
                  <ul className="space-y-0.5">
                    {content.success_framework.lagging_indicators.map((li: string, i: number) => (
                      <li key={i} className="text-xs text-slate-700 flex gap-1.5"><span className="text-slate-400">→</span>{li}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </Section>
      )}
      {content.sections?.slice(1).map((s: any, i: number) => (
        <Section key={i} title={s.title}>
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{s.content}</p>
        </Section>
      ))}
    </>
  );
}

// ── Shared components ─────────────────────────────────────────────────────────

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="px-5 py-4">
      <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h4>
      {children}
    </div>
  );
}

function MetricsTable({ metrics }: { metrics: Array<Record<string, any>> }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-slate-100">
            <th className="pb-1.5 text-left font-semibold text-slate-400">Metric</th>
            <th className="pb-1.5 text-center font-semibold text-slate-400">Target</th>
            <th className="pb-1.5 text-center font-semibold text-slate-400">Comp. Avg</th>
            <th className="pb-1.5 text-center font-semibold text-slate-400">Gap</th>
            <th className="pb-1.5 text-left font-semibold text-slate-400 pl-3">Interpretation</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((m, i) => {
            const delta = m.delta || m.gap;
            const isNegative = delta && (delta.startsWith("-") || parseFloat(delta) < 0);
            return (
              <tr key={i} className="border-b border-slate-50">
                <td className="py-2 pr-3 font-medium text-slate-700">{m.metric_name}</td>
                <td className="py-2 text-center font-mono text-slate-800">{String(m.target_value ?? "—")}</td>
                <td className="py-2 text-center font-mono text-slate-500">{String(m.competitor_avg ?? "—")}</td>
                <td className="py-2 text-center">
                  {delta ? (
                    <span className={cn("font-mono font-semibold", isNegative ? "text-red-600" : "text-emerald-600")}>
                      {delta}
                    </span>
                  ) : "—"}
                </td>
                <td className="py-2 pl-3 text-slate-500">{m.interpretation || m.revenue_implication || "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
