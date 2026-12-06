import type {
  AuthResponse,
  AuthUser,
  BatchSummary,
  BenchmarkRun,
  ChartType,
  ComplexityLevel,
  DatasetBatch,
  HealthResponse,
  OverviewResponse,
  RunSummary,
} from "../types";

export const TOKEN_STORAGE_KEY = "visiobench_auth_token";

function getAuthToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function withTokenQuery(url: string): string {
  const token = getAuthToken();
  if (!token) return url;
  const sep = url.includes("?") ? "&" : "?";
  return `${url}${sep}token=${encodeURIComponent(token)}`;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(init?.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(url, { ...init, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      const text = await res.text();
      if (text) detail = text;
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  register: (payload: { name: string; email: string; password: string }) =>
    requestJson<AuthResponse>("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    requestJson<AuthResponse>("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getMe: (token: string) =>
    requestJson<{ user: AuthUser }>("/api/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    }),

  logout: () =>
    requestJson<{ logged_out: boolean }>("/api/auth/logout", {
      method: "POST",
    }),

  resetWorkspace: () =>
    requestJson<{
      reset: boolean;
      workspace_id: string;
      charts_deleted: number;
      batches_deleted: number;
      runs_deleted: number;
    }>("/api/workspace/reset", {
      method: "POST",
    }),

  getHealth: () => requestJson<HealthResponse>("/api/health"),
  listModels: (
    provider: "gemini" | "groq" = "gemini",
    keys?: { geminiKey?: string; groqKey?: string }
  ) => {
    const headers: Record<string, string> = {};
    if (keys?.geminiKey?.trim()) {
      headers["X-Gemini-Api-Key"] = keys.geminiKey.trim();
    }
    if (keys?.groqKey?.trim()) {
      headers["X-Groq-Api-Key"] = keys.groqKey.trim();
    }
    return requestJson<{
      source: string;
      provider: string;
      default_model: string;
      models: { id: string; label: string; description: string; provider?: string }[];
    }>(`/api/models?provider=${encodeURIComponent(provider)}`, { headers });
  },
  getOverview: () => requestJson<OverviewResponse>("/api/overview"),
  listBatches: () => requestJson<BatchSummary[]>("/api/batches"),
  getBatch: (batchId: string) => requestJson<DatasetBatch>(`/api/batches/${encodeURIComponent(batchId)}`),

  generateBatch: (payload: {
    num_charts: number;
    chart_types: ChartType[];
    num_points: number | null;
    complexity: ComplexityLevel;
    seed: number;
    questions_per_chart: number;
    chart_theme: "publication_light" | "editorial_dark";
  }) =>
    requestJson<DatasetBatch>("/api/batches/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteBatch: (batchId: string) =>
    requestJson<{ deleted: string }>(`/api/batches/${encodeURIComponent(batchId)}`, {
      method: "DELETE",
    }),

  listEvaluations: () => requestJson<RunSummary[]>("/api/evaluations"),
  getEvaluation: (runId: string) =>
    requestJson<BenchmarkRun>(`/api/evaluations/${encodeURIComponent(runId)}`),

  startEvaluation: (
    payload: {
      batch_id: string | null;
      provider?: "auto" | "gemini" | "groq";
      model_name: string;
      max_questions: number | null;
      temperature: number;
      request_delay_ms: number;
    },
    keys?: { geminiKey?: string; groqKey?: string } | string
  ) => {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (typeof keys === "string") {
      if (keys.trim()) headers["X-Gemini-Api-Key"] = keys.trim();
    } else if (keys) {
      if (keys.geminiKey?.trim()) headers["X-Gemini-Api-Key"] = keys.geminiKey.trim();
      if (keys.groqKey?.trim()) headers["X-Groq-Api-Key"] = keys.groqKey.trim();
    }
    return requestJson<{
      run_id: string;
      batch_id: string;
      provider?: string;
      model_name: string;
      status: string;
      total_questions: number;
      run?: BenchmarkRun;
    }>("/api/evaluations/run", {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
  },

  chartUrl: (filename: string) => withTokenQuery(`/api/charts/${encodeURIComponent(filename)}`),
  batchZipUrl: (batchId: string) =>
    withTokenQuery(`/api/batches/${encodeURIComponent(batchId)}/export`),
  runCsvUrl: (runId: string) =>
    withTokenQuery(`/api/evaluations/${encodeURIComponent(runId)}/export/csv`),
  runJsonUrl: (runId: string) =>
    withTokenQuery(`/api/evaluations/${encodeURIComponent(runId)}/export/json`),
  runReportUrl: (runId: string) =>
    withTokenQuery(`/api/evaluations/${encodeURIComponent(runId)}/export/report`),
};
