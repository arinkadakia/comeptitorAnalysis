"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, Zap, Globe, Target, FileText, Settings2, CheckSquare, Square } from "lucide-react";
import Link from "next/link";
import { jobsApi } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Input, Textarea } from "@/components/ui/Input";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { PIPELINE_STAGES, type PipelineStage } from "@/lib/types";

const EXAMPLE_GOALS = [
  "Full go-to-market audit — ICP, positioning, funnel, and revenue roadmap",
  "Identify the #1 bottleneck limiting our revenue growth vs. top competitors",
  "Define our ICP and understand what pain points we're missing in our messaging",
  "Map our revenue funnel and find where we lose the most qualified prospects",
];

export default function NewJobPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [autoRun, setAutoRun] = useState(true);
  const [allStages, setAllStages] = useState(true);
  const [selectedStages, setSelectedStages] = useState<Set<PipelineStage>>(
    new Set(PIPELINE_STAGES.map((s) => s.id))
  );

  const [form, setForm] = useState({
    company_name: "",
    website: "",
    research_goal: "",
    notes: "",
  });

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  function toggleStage(id: PipelineStage) {
    setSelectedStages((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      setAllStages(next.size === PIPELINE_STAGES.length);
      return next;
    });
  }

  function toggleAll() {
    if (allStages) {
      setSelectedStages(new Set());
      setAllStages(false);
    } else {
      setSelectedStages(new Set(PIPELINE_STAGES.map((s) => s.id)));
      setAllStages(true);
    }
  }

  function validate(): boolean {
    const errors: Record<string, string> = {};
    if (!form.company_name.trim()) errors.company_name = "Company name is required";
    if (!form.website.trim()) errors.website = "Website is required";
    if (!form.research_goal.trim()) errors.research_goal = "Research goal is required";
    if (selectedStages.size === 0) errors.stages = "Select at least one pipeline stage";
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!validate()) return;

    setLoading(true);
    setError(null);

    const enabledStages = allStages ? null : Array.from(selectedStages);

    try {
      const job = await jobsApi.create({ ...form, enabled_stages: enabledStages });
      if (autoRun) {
        await jobsApi.run(job.id);
      }
      router.push(`/jobs/${job.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job");
      setLoading(false);
    }
  }

  return (
    <div className="p-8 max-w-2xl">
      <Link
        href="/jobs"
        className="mb-6 inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft size={14} />
        Back to Jobs
      </Link>

      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900">New Research Job</h1>
        <p className="mt-1 text-sm text-slate-500">
          Submit a company for a full go-to-market and revenue strategy analysis.
          The multi-agent pipeline covers ICP, customer pain, competitors, funnel,
          bottlenecks, revenue impact, and a prioritized roadmap.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Target Company */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50">
                <Globe size={13} className="text-brand-600" />
              </div>
              <h2 className="text-sm font-semibold text-slate-800">Target Company</h2>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 pt-4">
            <Input
              label="Company Name"
              placeholder="e.g. Acme Corp"
              value={form.company_name}
              onChange={(e) => setForm((f) => ({ ...f, company_name: e.target.value }))}
              error={fieldErrors.company_name}
            />
            <Input
              label="Website"
              placeholder="e.g. https://acme.com"
              type="url"
              value={form.website}
              onChange={(e) => setForm((f) => ({ ...f, website: e.target.value }))}
              error={fieldErrors.website}
              hint="Include https:// — the system will crawl this URL"
            />
          </CardContent>
        </Card>

        {/* Research Goal */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50">
                <Target size={13} className="text-brand-600" />
              </div>
              <h2 className="text-sm font-semibold text-slate-800">Research Goal</h2>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 pt-4">
            <Textarea
              label="Research Goal"
              placeholder="Describe what you want to learn or accomplish with this analysis..."
              rows={3}
              value={form.research_goal}
              onChange={(e) => setForm((f) => ({ ...f, research_goal: e.target.value }))}
              error={fieldErrors.research_goal}
              hint="Be specific — the planning agent tailors the workflow to your goal"
            />
            <div>
              <p className="mb-2 text-xs font-medium text-slate-500">Example goals:</p>
              <div className="flex flex-wrap gap-1.5">
                {EXAMPLE_GOALS.map((goal) => (
                  <button
                    key={goal}
                    type="button"
                    onClick={() => setForm((f) => ({ ...f, research_goal: goal }))}
                    className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600 hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700 transition-colors"
                  >
                    {goal}
                  </button>
                ))}
              </div>
            </div>
            <Textarea
              label="Notes (optional)"
              placeholder="Additional context, specific competitors to include, constraints..."
              rows={2}
              value={form.notes}
              onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
            />
          </CardContent>
        </Card>

        {/* Pipeline Stages */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50">
                  <Settings2 size={13} className="text-brand-600" />
                </div>
                <h2 className="text-sm font-semibold text-slate-800">Pipeline Stages</h2>
              </div>
              <button
                type="button"
                onClick={toggleAll}
                className="flex items-center gap-1.5 text-xs text-brand-600 hover:text-brand-700"
              >
                {allStages ? <CheckSquare size={13} /> : <Square size={13} />}
                {allStages ? "Deselect all" : "Select all"}
              </button>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Choose which stages to include. The comprehensive report covers all selected stages.
              Core data collection (competitor discovery, web crawl, extraction) always runs.
            </p>
          </CardHeader>
          <CardContent className="pt-2">
            <div className="space-y-1">
              {PIPELINE_STAGES.map((stage, index) => {
                const checked = selectedStages.has(stage.id);
                return (
                  <label
                    key={stage.id}
                    className={`flex cursor-pointer items-start gap-3 rounded-lg border px-3 py-2.5 transition-colors ${
                      checked
                        ? "border-brand-200 bg-brand-50"
                        : "border-slate-100 bg-white hover:border-slate-200"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleStage(stage.id)}
                      className="mt-0.5 h-3.5 w-3.5 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <span className="text-sm">{stage.icon}</span>
                        <span className="text-xs font-semibold text-slate-700">
                          {index + 1}. {stage.label}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">{stage.description}</p>
                    </div>
                  </label>
                );
              })}
            </div>
            {fieldErrors.stages && (
              <p className="mt-2 text-xs text-red-600">{fieldErrors.stages}</p>
            )}
            <div className="mt-3 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
              <p className="text-xs text-slate-500">
                <span className="font-medium text-slate-700">Always included:</span>{" "}
                Competitor discovery · Web crawl · Data extraction · Report synthesis
              </p>
            </div>
          </CardContent>
        </Card>

        {/* Run options */}
        <Card>
          <CardContent className="py-4">
            <label className="flex cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                checked={autoRun}
                onChange={(e) => setAutoRun(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              />
              <div>
                <p className="text-sm font-medium text-slate-800 flex items-center gap-1.5">
                  <Zap size={13} className="text-brand-500" />
                  Start workflow immediately
                </p>
                <p className="text-xs text-slate-500">
                  Uncheck to create the job first and trigger manually
                </p>
              </div>
            </label>
          </CardContent>
        </Card>

        {/* Error */}
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3">
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {/* Submit */}
        <div className="flex items-center justify-end gap-3">
          <Link href="/jobs">
            <Button variant="secondary" type="button">Cancel</Button>
          </Link>
          <Button type="submit" loading={loading}>
            <FileText size={14} />
            {autoRun ? "Create & Start Research" : "Create Job"}
          </Button>
        </div>
      </form>
    </div>
  );
}
