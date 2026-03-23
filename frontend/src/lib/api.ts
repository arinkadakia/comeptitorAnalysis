/**
 * API client — typed wrappers around backend endpoints.
 * All calls go through /api/* which Next.js rewrites to the FastAPI backend.
 */
import type {
  ResearchJob,
  JobListResponse,
  JobFullResponse,
  CreateJobForm,
  Report,
  ReportListResponse,
} from "@/lib/types";

const BASE = "/api";

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public detail?: unknown
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("auth_token");
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options?.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail: unknown;
    try {
      detail = await res.json();
    } catch {
      detail = await res.text();
    }
    throw new ApiError(res.status, `API error ${res.status}`, detail);
  }

  if (res.status === 204) return undefined as unknown as T;
  return res.json() as Promise<T>;
}

// ── Auth ────────────────────────────────────────────────────────────────────────

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user_id: string;
  name: string;
  email: string;
}

export const authApi = {
  register(name: string, email: string, password: string): Promise<AuthResponse> {
    return request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    });
  },

  login(email: string, password: string): Promise<AuthResponse> {
    return request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
};

// ── Jobs ───────────────────────────────────────────────────────────────────────

export const jobsApi = {
  list(page = 1, pageSize = 20): Promise<JobListResponse> {
    return request(`/jobs?page=${page}&page_size=${pageSize}`);
  },

  get(id: string): Promise<ResearchJob> {
    return request(`/jobs/${id}`);
  },

  getFull(id: string): Promise<JobFullResponse> {
    return request(`/jobs/${id}/full`);
  },

  create(payload: CreateJobForm): Promise<ResearchJob> {
    return request("/jobs", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  run(id: string): Promise<ResearchJob> {
    return request(`/jobs/${id}/run`, { method: "POST" });
  },

  delete(id: string): Promise<void> {
    return request(`/jobs/${id}`, { method: "DELETE" });
  },

  async downloadPdf(id: string): Promise<Blob> {
    const token = getToken();
    const headers: Record<string, string> = {};
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    const res = await fetch(`${BASE}/jobs/${id}/report.pdf`, { headers });
    if (!res.ok) {
      let detail: unknown;
      try {
        detail = await res.json();
      } catch {
        detail = await res.text();
      }
      throw new ApiError(res.status, `API error ${res.status}`, detail);
    }
    return res.blob();
  },
};

// ── Reports ────────────────────────────────────────────────────────────────────

export const reportsApi = {
  list(jobId: string): Promise<ReportListResponse> {
    return request(`/jobs/${jobId}/reports`);
  },

  get(jobId: string, reportId: string): Promise<Report> {
    return request(`/jobs/${jobId}/reports/${reportId}`);
  },
};

// ── Health ─────────────────────────────────────────────────────────────────────

export const healthApi = {
  check(): Promise<{ status: string }> {
    return request("/health");
  },
};

export { ApiError };
