"use client";

import { CheckCircle2, XCircle, Clock, Loader2, SkipForward, ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { cn, formatDuration } from "@/lib/utils";
import type { AgentRun, AgentRunStatus } from "@/lib/types";

// All 9 agents in pipeline order
const PIPELINE: { id: string; label: string; description: string }[] = [
  { id: "planner", label: "Planner", description: "Tailors research plan to your goal" },
  { id: "competitor_discovery", label: "Competitor Discovery", description: "Finds real competitors via web search" },
  { id: "web_research", label: "Web Research", description: "Crawls target + competitor sites" },
  { id: "extraction", label: "Data Extraction", description: "Extracts 10 BI dimensions per company" },
  { id: "positioning", label: "Positioning Analysis", description: "Compares messaging and market position" },
  { id: "conversion_audit", label: "Conversion Audit", description: "Audits CTAs, forms, and conversion paths" },
  { id: "gtm_strategy", label: "GTM Strategy", description: "Analyzes ICP, channels, revenue levers" },
  { id: "critic", label: "Quality Review", description: "Reviews findings for consistency and gaps" },
  { id: "report_synthesis", label: "Report Synthesis", description: "Generates all 6 strategic reports" },
];

interface AgentRunTraceProps {
  runs: AgentRun[];
}

export function AgentRunTrace({ runs }: AgentRunTraceProps) {
  const [expandedRun, setExpandedRun] = useState<string | null>(null);

  // Map run data by agent name
  const runByAgent: Record<string, AgentRun> = {};
  for (const run of runs) {
    runByAgent[run.agent_name] = run;
  }

  // Calculate overall stats
  const completedCount = runs.filter(r => r.status === "completed").length;
  const failedCount = runs.filter(r => r.status === "failed").length;
  const runningRun = runs.find(r => r.status === "running");

  return (
    <div>
      {/* Progress bar */}
      {runs.length > 0 && (
        <div className="mb-4 rounded-lg border border-slate-100 bg-slate-50 px-4 py-3">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold text-slate-600">Pipeline Progress</span>
            <span className="text-xs text-slate-400">{completedCount}/{PIPELINE.length} agents complete</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
            <div
              className="h-full rounded-full bg-brand-500 transition-all duration-500"
              style={{ width: `${(completedCount / PIPELINE.length) * 100}%` }}
            />
          </div>
          {failedCount > 0 && (
            <p className="mt-1.5 text-[11px] text-red-500">{failedCount} agent{failedCount > 1 ? "s" : ""} failed</p>
          )}
          {runningRun && (
            <p className="mt-1.5 text-[11px] text-blue-500 flex items-center gap-1">
              <Loader2 size={10} className="animate-spin" />
              Currently running: {PIPELINE.find(p => p.id === runningRun.agent_name)?.label || runningRun.agent_name}
            </p>
          )}
        </div>
      )}

      {/* Pipeline steps */}
      <div className="space-y-1.5">
        {PIPELINE.map((step, index) => {
          const run = runByAgent[step.id];
          const status: AgentRunStatus = run?.status || (runs.length === 0 ? "queued" : "queued");
          const isExpanded = expandedRun === step.id;

          return (
            <div key={step.id}>
              {/* Connector line */}
              {index > 0 && (
                <div className="flex justify-start ml-5 h-1.5">
                  <div className="w-px bg-slate-200" />
                </div>
              )}

              <div
                className={cn(
                  "rounded-lg border overflow-hidden transition-colors",
                  status === "completed" && "border-emerald-200 bg-emerald-50",
                  status === "failed" && "border-red-200 bg-red-50",
                  status === "running" && "border-blue-200 bg-blue-50",
                  (status === "queued" || status === "skipped") && "border-slate-100 bg-white",
                )}
              >
                <button
                  onClick={() => run && setExpandedRun(isExpanded ? null : step.id)}
                  className={cn(
                    "flex w-full items-center gap-3 px-4 py-2.5 text-left",
                    run ? "cursor-pointer" : "cursor-default"
                  )}
                >
                  {/* Status icon */}
                  <div className="flex-shrink-0 w-5 flex items-center justify-center">
                    {status === "completed" && <CheckCircle2 size={14} className="text-emerald-500" />}
                    {status === "failed" && <XCircle size={14} className="text-red-500" />}
                    {status === "running" && <Loader2 size={14} className="animate-spin text-blue-500" />}
                    {(status === "queued" || status === "skipped") && (
                      <div className="h-4 w-4 rounded-full border-2 border-slate-200 bg-white" />
                    )}
                  </div>

                  {/* Step info */}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className={cn(
                        "text-xs font-semibold",
                        status === "completed" && "text-emerald-800",
                        status === "failed" && "text-red-800",
                        status === "running" && "text-blue-800",
                        (status === "queued" || status === "skipped") && "text-slate-400",
                      )}>
                        {step.label}
                      </span>
                      {run?.llm_model && (
                        <span className="text-[10px] font-mono text-slate-400">{run.llm_model}</span>
                      )}
                    </div>
                    {status === "queued" && (
                      <p className="text-[11px] text-slate-400">{step.description}</p>
                    )}
                    {run?.input_summary && status !== "queued" && (
                      <p className="text-[11px] text-slate-500 truncate">{run.input_summary}</p>
                    )}
                    {run?.error_message && (
                      <p className="text-[11px] text-red-600 truncate">{run.error_message}</p>
                    )}
                  </div>

                  {/* Duration */}
                  <div className="flex-shrink-0 flex items-center gap-2">
                    {run?.duration_seconds != null && (
                      <span className="text-[11px] font-mono text-slate-400">
                        {formatDuration(run.duration_seconds)}
                      </span>
                    )}
                    {run && (
                      isExpanded
                        ? <ChevronDown size={12} className="text-slate-400" />
                        : <ChevronRight size={12} className="text-slate-400" />
                    )}
                  </div>
                </button>

                {/* Expanded details */}
                {isExpanded && run && (
                  <div className="border-t border-slate-100 px-4 py-3 bg-white">
                    <p className="text-[11px] text-slate-400 mb-1.5">Agent: {run.agent_name} v{run.agent_version || "—"}</p>
                    {run.input_summary && (
                      <div className="mb-2">
                        <p className="text-[10px] font-semibold uppercase text-slate-400 mb-0.5">Input</p>
                        <p className="text-xs text-slate-600 font-mono bg-slate-50 rounded px-2 py-1.5 whitespace-pre-wrap">{run.input_summary}</p>
                      </div>
                    )}
                    {run.error_message && (
                      <div className="mt-1">
                        <p className="text-[10px] font-semibold uppercase text-red-400 mb-0.5">Error</p>
                        <p className="text-xs text-red-700 font-mono bg-red-50 rounded px-2 py-1.5">{run.error_message}</p>
                      </div>
                    )}
                    <p className="mt-1.5 text-[10px] text-slate-300">
                      Started: {run.started_at ? new Date(run.started_at).toLocaleTimeString() : "—"}
                      {run.completed_at && ` → ${new Date(run.completed_at).toLocaleTimeString()}`}
                    </p>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
