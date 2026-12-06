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

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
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

  getHealth: () => requestJson<HealthResponse>("/api/health"),
  listModels: (sessionApiKey?: string) => {
    const headers: Record<string, string> = {};
    if (sessionApiKey && sessionApiKey.trim()) {
      headers["X-Gemini-Api-Key"] = sessionApiKey.trim();
    }
    return requestJson<{
      source: string;
      default_model: string;
      models: { id: string; label: string; description: string }[];
    }>("/api/models", { headers });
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
      model_name: string;
      max_questions: number | null;
      temperature: number;
      request_delay_ms: number;
    },
    sessionApiKey?: string
  ) => {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (sessionApiKey && sessionApiKey.trim()) {
      headers["X-Gemini-Api-Key"] = sessionApiKey.trim();
    }
    return requestJson<{
      run_id: string;
      batch_id: string;
      model_name: string;
      status: string;
      total_questions: number;
    }>("/api/evaluations/run", {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
  },

  chartUrl: (filename: string) => `/api/charts/${encodeURIComponent(filename)}`,
  batchZipUrl: (batchId: string) => `/api/batches/${encodeURIComponent(batchId)}/export`,
  runCsvUrl: (runId: string) => `/api/evaluations/${encodeURIComponent(runId)}/export/csv`,
  runJsonUrl: (runId: string) => `/api/evaluations/${encodeURIComponent(runId)}/export/json`,
  runReportUrl: (runId: string) => `/api/evaluations/${encodeURIComponent(runId)}/export/report`,
};
