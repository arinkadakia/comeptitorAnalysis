"use client";

import { useState } from "react";
import Link from "next/link";
import { ExternalLink, Calendar, ArrowRight, Trash2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/Card";
import { JobStatusBadge } from "./JobStatusBadge";
import { formatRelativeTime } from "@/lib/utils";
import { jobsApi } from "@/lib/api";
import type { ResearchJob } from "@/lib/types";

interface JobCardProps {
  job: ResearchJob;
  onDeleted?: (id: string) => void;
}

export function JobCard({ job, onDeleted }: JobCardProps) {
  const [confirming, setConfirming] = useState(false);
  const [hidden, setHidden] = useState(false);

  function handleDeleteClick(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    setConfirming(true);
  }

  function handleConfirm(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    setHidden(true);
    onDeleted?.(job.id);
    jobsApi.delete(job.id).catch(() => setHidden(false));
  }

  function handleCancel(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    setConfirming(false);
  }

  if (hidden) return null;

  return (
    <Card hover>
      <CardContent className="py-5">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="truncate text-sm font-semibold text-slate-900">
                {job.company_name}
              </h3>
              <JobStatusBadge status={job.status} />
            </div>

            <a
              href={job.website}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-brand-600 transition-colors"
              onClick={(e) => e.stopPropagation()}
            >
              <ExternalLink size={10} />
              {job.website.replace(/^https?:\/\//, "")}
            </a>

            <p className="mt-2 text-xs text-slate-500 line-clamp-2">
              {job.research_goal}
            </p>

            <div className="mt-3 flex items-center gap-1 text-xs text-slate-400">
              <Calendar size={11} />
              {formatRelativeTime(job.created_at)}
            </div>
          </div>

          <div className="flex flex-shrink-0 items-center gap-1">
            {confirming ? (
              <>
                <button
                  onClick={handleConfirm}
                  className="flex h-8 items-center rounded-lg border border-red-300 bg-red-50 px-2 text-xs font-medium text-red-600 hover:bg-red-100 transition-colors"
                >
                  Delete
                </button>
                <button
                  onClick={handleCancel}
                  className="flex h-8 items-center rounded-lg border border-slate-200 px-2 text-xs text-slate-500 hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
              </>
            ) : (
              <button
                onClick={handleDeleteClick}
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 text-slate-400 hover:border-red-300 hover:text-red-500 transition-colors"
                title="Delete job"
              >
                <Trash2 size={13} />
              </button>
            )}

            <Link
              href={`/jobs/${job.id}`}
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 text-slate-400 hover:border-brand-300 hover:text-brand-600 transition-colors"
            >
              <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
