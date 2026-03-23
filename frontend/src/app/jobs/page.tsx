"use client";

/**
 * Jobs list page — shows all research jobs with status filtering.
 */
import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { jobsApi } from "@/lib/api";
import { JobCard } from "@/components/jobs/JobCard";
import { Button } from "@/components/ui/Button";
import { PageSpinner } from "@/components/ui/Spinner";
import type { ResearchJob } from "@/lib/types";

export default function JobsPage() {
  const [jobs, setJobs] = useState<ResearchJob[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    jobsApi
      .list(1, 100)
      .then((data) => {
        setJobs(data.items);
        setTotal(data.total);
      })
      .catch(() => {
        setJobs([]);
        setTotal(0);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <PageSpinner />;

  return (
    <div className="p-8 max-w-5xl">
      <div className="mb-8 flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Research Jobs</h1>
          <p className="mt-1 text-sm text-slate-500">
            {total} job{total !== 1 ? "s" : ""} total
          </p>
        </div>
        <Link href="/jobs/new">
          <Button>
            <Plus size={14} />
            New Research
          </Button>
        </Link>
      </div>

      {jobs.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-white py-20">
          <p className="text-sm font-medium text-slate-700">No jobs yet</p>
          <p className="mt-1 text-xs text-slate-400">
            Create your first research job
          </p>
          <Link href="/jobs/new" className="mt-4">
            <Button size="sm">
              <Plus size={13} />
              New Research
            </Button>
          </Link>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {jobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              onDeleted={(id) => {
                setJobs((prev) => prev.filter((j) => j.id !== id));
                setTotal((prev) => prev - 1);
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
