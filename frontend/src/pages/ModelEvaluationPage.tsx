import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, KeyRound, Play, RefreshCw, Terminal } from "lucide-react";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { BatchSummary, BenchmarkRun, HealthResponse } from "../types";

interface ModelEvaluationPageProps {
  health: HealthResponse | null;
  batches: BatchSummary[];
  onRunCompleted: (run: BenchmarkRun) => void;
}

export const ModelEvaluationPage: React.FC<ModelEvaluationPageProps> = ({
  health,
  batches,
  onRunCompleted,
}) => {
  const [selectedBatchId, setSelectedBatchId] = useState<string>(batches[0]?.batch_id ?? "");
  const [modelName, setModelName] = useState<string>(health?.default_model ?? "gemini-3.5-flash-lite");
  const [modelOptions, setModelOptions] = useState(health?.suggested_models ?? []);
  const [refreshingModels, setRefreshingModels] = useState(false);
  const [customModel, setCustomModel] = useState<string>("");
  const [maxQuestions, setMaxQuestions] = useState<number>(20);
  const [temperature, setTemperature] = useState<number>(0.0);
  const [delayMs, setDelayMs] = useState<number>(500);
  const [sessionApiKey, setSessionApiKey] = useState<string>(() => {
    try {
      return window.sessionStorage.getItem("visiobench_session_api_key") || "";
    } catch {
      return "";
    }
  });
  const [showKeyOverride, setShowKeyOverride] = useState(false);
  const [activeRun, setActiveRun] = useState<BenchmarkRun | null>(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedBatchId && batches.length > 0) {
      setSelectedBatchId(batches[0].batch_id);
    }
  }, [batches, selectedBatchId]);

  useEffect(() => {
    if (health?.suggested_models?.length && modelOptions.length === 0) {
      setModelOptions(health.suggested_models);
    }
    if (health?.default_model) {
      setModelName((prev) => prev || health.default_model);
    }
  }, [health, modelOptions.length]);

  const handleRefreshModels = async () => {
    setRefreshingModels(true);
    try {
      const resp = await api.listModels(sessionApiKey);
      if (resp.models.length > 0) {
        setModelOptions(resp.models);
        if (!resp.models.some((m) => m.id === modelName)) {
          setModelName(resp.models[0].id);
        }
      }
    } catch {
      // Fallback gracefully to preset models
    } finally {
      setRefreshingModels(false);
    }
  };

  useEffect(() => {
    if (!activeRun || activeRun.status !== "running") return;
    const timer = window.setInterval(async () => {
      try {
        const latest = await api.getEvaluation(activeRun.run_id);
        setActiveRun(latest);
        if (latest.status !== "running") {
          window.clearInterval(timer);
          onRunCompleted(latest);
        }
      } catch {
        window.clearInterval(timer);
      }
    }, 1000);
    return () => window.clearInterval(timer);
  }, [activeRun, onRunCompleted]);

  const updateSessionApiKey = (val: string) => {
    setSessionApiKey(val);
    try {
      if (val.trim()) {
        window.sessionStorage.setItem("visiobench_session_api_key", val);
      } else {
        window.sessionStorage.removeItem("visiobench_session_api_key");
      }
    } catch {
      // Ignore storage errors in restricted contexts
    }
  };

  const effectiveModel = customModel.trim() || modelName;
  const serverKeyReady = health?.api_key_configured ?? false;
  const anyKeyReady = serverKeyReady || sessionApiKey.trim().length > 0;

  const handleStartEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStarting(true);
    try {
      const started = await api.startEvaluation(
        {
          batch_id: selectedBatchId || null,
          model_name: effectiveModel,
          max_questions: maxQuestions > 0 ? maxQuestions : null,
          temperature,
          request_delay_ms: delayMs,
        },
        sessionApiKey
      );
      const initialRun = await api.getEvaluation(started.run_id);
      setActiveRun(initialRun);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start evaluation.");
    } finally {
      setStarting(false);
    }
  };

  const progressPct =
    activeRun && activeRun.total_questions > 0
      ? Math.round((activeRun.completed_questions / activeRun.total_questions) * 100)
      : 0;

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Header */}
      <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
        <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
          STAGE 02 // REAL MULTIMODAL EVALUATION
        </span>
        <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
          Model Evaluation
        </h1>
        <p className="text-sm text-[#A0A0A0] max-w-2xl">
          Evaluates vision-capable AI models via the official Google Gen AI SDK. Only the rendered
          chart image and question are sent to the model — never the underlying structured dataset.
        </p>
      </div>

      {/* Honest API Key Status Panel */}
      <div
        className={`rounded-xl border p-5 space-y-3 ${
          anyKeyReady
            ? "border-[#A3E635]/30 bg-[#111111]"
            : "border-amber-500/30 bg-[#111111]"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            {anyKeyReady ? (
              <CheckCircle2 className="w-4 h-4 text-[#A3E635]" />
            ) : (
              <AlertCircle className="w-4 h-4 text-amber-400" />
            )}
            <span className="text-sm font-semibold text-[#F5F5F5]">
              {serverKeyReady
                ? "Server GEMINI_API_KEY active (loaded from .env — ready to run without pasting)"
                : sessionApiKey.trim()
                ? "Session Gemini API key saved for this browser tab"
                : "GEMINI_API_KEY not detected on server"}
            </span>
          </div>
          <div className="flex items-center gap-3">
            {serverKeyReady && (
              <button
                type="button"
                onClick={() => setShowKeyOverride((prev) => !prev)}
                className="font-mono-tech text-[10px] uppercase tracking-wider text-[#A0A0A0] hover:text-[#F5F5F5] underline cursor-pointer"
              >
                {showKeyOverride ? "Hide Override" : "Override Key"}
              </button>
            )}
            <span className="font-mono-tech text-[10px] uppercase tracking-wider text-[#656565]">
              NEVER HARDCODED · ENV OR SESSION HEADER
            </span>
          </div>
        </div>

        {!serverKeyReady && (
          <div className="rounded-lg border border-[#222222] bg-[#0B0B0B] p-4 space-y-3 text-xs text-[#A0A0A0]">
            <p className="text-[#E5E5E5] font-medium flex items-center gap-2">
              <Terminal className="w-3.5 h-3.5 text-[#A3E635]" />
              Option A: Configure GEMINI_API_KEY in your environment or .env file
            </p>
            <pre className="rounded border border-[#1E1E1E] bg-[#050505] p-2.5 font-mono-tech text-[11px] text-[#D4D4D4] overflow-x-auto">
              GEMINI_API_KEY=your_google_ai_studio_key
            </pre>
            <p className="text-[#E5E5E5] font-medium flex items-center gap-2 pt-1">
              <KeyRound className="w-3.5 h-3.5 text-[#A3E635]" />
              Option B: Provide a temporary session-only key below (kept in browser session storage, never saved to server disk)
            </p>
          </div>
        )}

        {(!serverKeyReady || showKeyOverride) && (
          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              {serverKeyReady
                ? "Optional Runtime API Key Override (leave empty to use server .env key)"
                : "Session GEMINI_API_KEY"}
            </label>
            <input
              type="password"
              placeholder="Paste your Gemini API key..."
              value={sessionApiKey}
              onChange={(e) => updateSessionApiKey(e.target.value)}
              className="w-full max-w-lg rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            />
          </div>
        )}
      </div>

      {/* Evaluation Configuration Form */}
      <form
        onSubmit={handleStartEvaluation}
        className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-5"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Dataset Batch
            </label>
            <select
              value={selectedBatchId}
              onChange={(e) => setSelectedBatchId(e.target.value)}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            >
              {batches.length === 0 ? (
                <option value="">No batches available — generate one first</option>
              ) : (
                batches.map((b) => (
                  <option key={b.batch_id} value={b.batch_id}>
                    {b.batch_id} ({b.num_charts} charts, {b.num_questions} Qs, {b.complexity})
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                Gemini Model
              </label>
              <button
                type="button"
                onClick={handleRefreshModels}
                disabled={refreshingModels}
                className="inline-flex items-center gap-1 font-mono-tech text-[10px] text-[#A3E635] hover:underline disabled:opacity-50 cursor-pointer"
              >
                <RefreshCw className={`w-2.5 h-2.5 ${refreshingModels ? "animate-spin" : ""}`} />
                Discover Live
              </button>
            </div>
            <select
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            >
              {(modelOptions.length > 0 ? modelOptions : health?.suggested_models ?? []).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label} ({m.id})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Custom Model ID (Optional)
            </label>
            <input
              type="text"
              placeholder="e.g. gemini-3.5-flash-lite"
              value={customModel}
              onChange={(e) => setCustomModel(e.target.value)}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Max Questions (0 = All)
            </label>
            <input
              type="number"
              min={0}
              max={500}
              value={maxQuestions}
              onChange={(e) => setMaxQuestions(Number(e.target.value))}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end">
          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Temperature ({temperature.toFixed(1)})
            </label>
            <input
              type="range"
              min={0}
              max={1}
              step={0.1}
              value={temperature}
              onChange={(e) => setTemperature(Number(e.target.value))}
              className="w-full accent-[#A3E635]"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Request Delay (ms)
            </label>
            <input
              type="number"
              min={0}
              max={10000}
              step={100}
              value={delayMs}
              onChange={(e) => setDelayMs(Number(e.target.value))}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-xs text-[#F5F5F5]"
            />
            <p className="text-[10px] text-[#656565]">
              Auto-retries 429 rate limits; use 2000ms+ on free-tier keys for steady pacing.
            </p>
          </div>

          <div className="lg:col-span-2 flex justify-end">
            <button
              type="submit"
              disabled={starting || activeRun?.status === "running" || batches.length === 0}
              className="inline-flex items-center gap-2 rounded-md bg-[#F5F5F5] px-5 py-2.5 text-xs font-semibold text-[#050505] hover:bg-[#A3E635] disabled:opacity-50 transition-colors cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              {activeRun?.status === "running"
                ? `Evaluating (${activeRun.completed_questions}/${activeRun.total_questions})...`
                : `Run Benchmark (${effectiveModel})`}
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
            {error}
          </div>
        )}
      </form>

      {/* Live Evaluation Progress & Stream */}
      {activeRun && (
        <div className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-3">
                <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
                  Run <span className="font-mono-tech">{activeRun.run_id}</span>
                </h2>
                <StatusBadge status={activeRun.status} />
              </div>
              <p className="text-xs text-[#A0A0A0] mt-0.5">
                Model: {activeRun.model_name} · Batch: {activeRun.batch_id}
              </p>
            </div>
            <div className="font-mono-tech text-xs text-[#F5F5F5]">
              {activeRun.completed_questions} / {activeRun.total_questions} ({progressPct}%)
            </div>
          </div>

          <div className="h-2 w-full rounded-full bg-[#1C1C1C] overflow-hidden">
            <div
              className="h-full bg-[#A3E635] transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>

          {activeRun.metrics && (
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3">
                <div className="font-mono-tech text-[10px] text-[#656565]">ACCURACY</div>
                <div className="font-display text-xl font-bold text-[#A3E635]">
                  {activeRun.metrics.overall_accuracy !== null
                    ? `${activeRun.metrics.overall_accuracy.toFixed(1)}%`
                    : "N/A"}
                </div>
              </div>
              <div className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3">
                <div className="font-mono-tech text-[10px] text-[#656565]">CORRECT</div>
                <div className="font-display text-xl font-bold text-[#F5F5F5]">
                  {activeRun.metrics.correct_count}
                </div>
              </div>
              <div className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3">
                <div className="font-mono-tech text-[10px] text-[#656565]">INCORRECT</div>
                <div className="font-display text-xl font-bold text-red-400">
                  {activeRun.metrics.incorrect_count}
                </div>
              </div>
              <div className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3">
                <div className="font-mono-tech text-[10px] text-[#656565]">API ERRORS</div>
                <div className="font-display text-xl font-bold text-amber-300">
                  {activeRun.metrics.api_error_count}
                </div>
              </div>
              <div className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3">
                <div className="font-mono-tech text-[10px] text-[#656565]">AVG LATENCY</div>
                <div className="font-display text-xl font-bold text-[#F5F5F5]">
                  {activeRun.metrics.avg_latency_ms !== null
                    ? `${activeRun.metrics.avg_latency_ms.toFixed(0)}ms`
                    : "N/A"}
                </div>
              </div>
            </div>
          )}

          {activeRun.results.length > 0 && (
            <div className="overflow-x-auto max-h-96">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#222222] font-mono-tech text-[10px] uppercase text-[#656565]">
                    <th className="py-2 pr-3">Question ID</th>
                    <th className="py-2 pr-3">Category</th>
                    <th className="py-2 pr-3">Expected</th>
                    <th className="py-2 pr-3">Model Answer</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1A1A1A]">
                  {activeRun.results.map((r) => (
                    <tr key={r.question_id}>
                      <td className="py-2.5 pr-3 font-mono-tech text-[#D4D4D4]">{r.question_id}</td>
                      <td className="py-2.5 pr-3 text-[#A0A0A0]">{r.category}</td>
                      <td className="py-2.5 pr-3 font-mono-tech text-[#F5F5F5]">{r.expected_answer}</td>
                      <td className="py-2.5 pr-3 font-mono-tech text-[#D4D4D4]">
                        {r.parsed_model_answer || r.error_message || "—"}
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge status={r.status} />
                      </td>
                      <td className="py-2.5 font-mono-tech text-[#A0A0A0]">
                        {r.latency_ms !== null ? `${r.latency_ms.toFixed(0)} ms` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
