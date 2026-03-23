"use client";

/**
 * Dashboard — shows summary stats and recent jobs.
 */
import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Search, FileText, Zap, ArrowRight } from "lucide-react";
import { jobsApi } from "@/lib/api";
import { JobCard } from "@/components/jobs/JobCard";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { PageSpinner } from "@/components/ui/Spinner";
import type { ResearchJob, JobStatus } from "@/lib/types";

function StatCard({
  label,
  value,
  icon: Icon,
  color,
}: {
  label: string;
  value: number;
  icon: React.ElementType;
  color: string;
}) {
  return (
    <Card>
      <CardContent className="py-5">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-slate-500">{label}</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">{value}</p>
          </div>
          <div
            className={`flex h-10 w-10 items-center justify-center rounded-xl ${color}`}
          >
            <Icon size={18} className="text-white" />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const [jobs, setJobs] = useState<ResearchJob[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    jobsApi
      .list(1, 50)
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

  const byStatus = jobs.reduce(
    (acc, job) => {
      acc[job.status] = (acc[job.status] || 0) + 1;
      return acc;
    },
    {} as Record<JobStatus, number>
  );

  const recentJobs = jobs.slice(0, 5);

  return (
    <div className="p-8 max-w-5xl">
      {/* Header */}
      <div className="mb-8 flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">
            Multi-agent competitor research platform
          </p>
        </div>
        <Link href="/jobs/new">
          <Button>
            <Plus size={14} />
            New Research
          </Button>
        </Link>
      </div>

      {/* Stats */}
      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Total Jobs"
          value={total}
          icon={Search}
          color="bg-brand-600"
        />
        <StatCard
          label="Completed"
          value={byStatus.completed || 0}
          icon={FileText}
          color="bg-emerald-500"
        />
        <StatCard
          label="Running"
          value={byStatus.running || 0}
          icon={Zap}
          color="bg-blue-500"
        />
        <StatCard
          label="Failed"
          value={byStatus.failed || 0}
          icon={Search}
          color="bg-red-400"
        />
      </div>

      {/* Recent jobs */}
      <div>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-700">Recent Jobs</h2>
          <Link
            href="/jobs"
            className="flex items-center gap-1 text-xs text-brand-600 hover:text-brand-700"
          >
            View all
            <ArrowRight size={12} />
          </Link>
        </div>

        {recentJobs.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-white py-16">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100">
              <Search size={20} className="text-slate-400" />
            </div>
            <p className="text-sm font-medium text-slate-700">
              No research jobs yet
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Submit your first research job to get started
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
            {recentJobs.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
