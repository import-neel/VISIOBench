import React, { useEffect, useState } from "react";
import { AlertCircle, KeyRound, Play, RefreshCw, Terminal } from "lucide-react";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { BatchSummary, BenchmarkRun, HealthResponse, ModelOption } from "../types";

interface ModelEvaluationPageProps {
  health: HealthResponse | null;
  batches: BatchSummary[];
  onRunCompleted: (run: BenchmarkRun) => void;
}

type EvalMode = "gemini" | "groq" | "both";

export const ModelEvaluationPage: React.FC<ModelEvaluationPageProps> = ({
  health,
  batches,
  onRunCompleted,
}) => {
  const [evalMode, setEvalMode] = useState<EvalMode>("gemini");
  const [selectedBatchId, setSelectedBatchId] = useState<string>(batches[0]?.batch_id ?? "");

  // Gemini state
  const [geminiModel, setGeminiModel] = useState<string>(
    health?.default_model ?? "gemini-3.5-flash-lite"
  );
  const [geminiOptions, setGeminiOptions] = useState<ModelOption[]>(
    health?.suggested_models ?? []
  );
  const [customGeminiModel, setCustomGeminiModel] = useState<string>("");
  const [refreshingGemini, setRefreshingGemini] = useState(false);

  // Groq state
  const [groqModel, setGroqModel] = useState<string>(
    health?.default_groq_model ?? "qwen/qwen3.8-27b"
  );
  const [groqOptions, setGroqOptions] = useState<ModelOption[]>(
    health?.suggested_groq_models ?? []
  );
  const [customGroqModel, setCustomGroqModel] = useState<string>("");
  const [refreshingGroq, setRefreshingGroq] = useState(false);

  // Shared config
  const [maxQuestions, setMaxQuestions] = useState<number>(20);
  const [temperature, setTemperature] = useState<number>(0.0);
  const [delayMs, setDelayMs] = useState<number>(0);

  // Keys
  const [sessionGeminiKey, setSessionGeminiKey] = useState<string>(() => {
    try {
      return window.sessionStorage.getItem("visiobench_session_api_key") || "";
    } catch {
      return "";
    }
  });
  const [sessionGroqKey, setSessionGroqKey] = useState<string>(() => {
    try {
      return window.sessionStorage.getItem("visiobench_session_groq_key") || "";
    } catch {
      return "";
    }
  });

  // Active runs (1 run for single provider, up to 2 for Compare Both)
  const [activeRuns, setActiveRuns] = useState<BenchmarkRun[]>([]);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedBatchId && batches.length > 0) {
      setSelectedBatchId(batches[0].batch_id);
    }
  }, [batches, selectedBatchId]);

  useEffect(() => {
    if (health?.suggested_models?.length && geminiOptions.length === 0) {
      setGeminiOptions(health.suggested_models);
    }
    if (health?.suggested_groq_models?.length && groqOptions.length === 0) {
      setGroqOptions(health.suggested_groq_models);
    }
    if (health?.default_model) {
      setGeminiModel((prev) => prev || health.default_model);
    }
    const defaultGroq = health?.default_groq_model;
    if (defaultGroq) {
      setGroqModel((prev) => prev || defaultGroq);
    }
  }, [health, geminiOptions.length, groqOptions.length]);

  const anyRunning = activeRuns.some((r) => r.status === "running");

  useEffect(() => {
    if (!anyRunning) return;
    const runningIds = activeRuns.filter((r) => r.status === "running").map((r) => r.run_id);
    const timer = window.setInterval(async () => {
      try {
        const updated = await Promise.all(
          activeRuns.map((r) =>
            runningIds.includes(r.run_id) ? api.getEvaluation(r.run_id) : Promise.resolve(r)
          )
        );
        setActiveRuns(updated);
        const newlyFinished = updated.filter(
          (u) => runningIds.includes(u.run_id) && u.status !== "running"
        );
        if (newlyFinished.length > 0 && updated.every((u) => u.status !== "running")) {
          onRunCompleted(newlyFinished[newlyFinished.length - 1]);
        }
      } catch {
        window.clearInterval(timer);
      }
    }, 600);
    return () => window.clearInterval(timer);
  }, [activeRuns, anyRunning, onRunCompleted]);

  const updateKey = (
    storageKey: string,
    setter: React.Dispatch<React.SetStateAction<string>>,
    val: string
  ) => {
    setter(val);
    try {
      if (val.trim()) {
        window.sessionStorage.setItem(storageKey, val);
      } else {
        window.sessionStorage.removeItem(storageKey);
      }
    } catch {
      // Ignore storage errors
    }
  };

  const handleRefreshModels = async (provider: "gemini" | "groq") => {
    const setBusy = provider === "groq" ? setRefreshingGroq : setRefreshingGemini;
    setBusy(true);
    try {
      const resp = await api.listModels(provider, {
        geminiKey: sessionGeminiKey,
        groqKey: sessionGroqKey,
      });
      if (resp.models.length > 0) {
        if (provider === "groq") {
          setGroqOptions(resp.models);
          if (!resp.models.some((m) => m.id === groqModel)) {
            setGroqModel(resp.models[0].id);
          }
        } else {
          setGeminiOptions(resp.models);
          if (!resp.models.some((m) => m.id === geminiModel)) {
            setGeminiModel(resp.models[0].id);
          }
        }
      }
    } catch {
      // Fallback gracefully to preset list
    } finally {
      setBusy(false);
    }
  };

  const geminiServerReady = health?.gemini_api_key_configured ?? health?.api_key_configured ?? false;
  const groqServerReady = health?.groq_api_key_configured ?? false;
  const geminiReady = geminiServerReady || sessionGeminiKey.trim().length > 0;
  const groqReady = groqServerReady || sessionGroqKey.trim().length > 0;

  const effectiveGemini = customGeminiModel.trim() || geminiModel;
  const effectiveGroq = customGroqModel.trim() || groqModel;

  const needsGemini = evalMode === "gemini" || evalMode === "both";
  const needsGroq = evalMode === "groq" || evalMode === "both";
  const requiredKeysReady =
    (!needsGemini || geminiReady) && (!needsGroq || groqReady);

  const handleStartEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStarting(true);
    try {
      const requests: Promise<{
        run_id: string;
        batch_id: string;
        model_name: string;
        status: string;
        total_questions: number;
      }>[] = [];

      if (needsGemini) {
        requests.push(
          api.startEvaluation(
            {
              batch_id: selectedBatchId || null,
              provider: "gemini",
              model_name: effectiveGemini,
              max_questions: maxQuestions > 0 ? maxQuestions : null,
              temperature,
              request_delay_ms: delayMs,
            },
            { geminiKey: sessionGeminiKey, groqKey: sessionGroqKey }
          )
        );
      }
      if (needsGroq) {
        requests.push(
          api.startEvaluation(
            {
              batch_id: selectedBatchId || null,
              provider: "groq",
              model_name: effectiveGroq,
              max_questions: maxQuestions > 0 ? maxQuestions : null,
              temperature,
              request_delay_ms: delayMs,
            },
            { geminiKey: sessionGeminiKey, groqKey: sessionGroqKey }
          )
        );
      }

      const started = await Promise.all(requests);
      const initialRuns = await Promise.all(started.map((s) => api.getEvaluation(s.run_id)));
      setActiveRuns(initialRuns);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start evaluation.");
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Header */}
      <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
        <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
          STAGE 02 // MULTIMODAL EVALUATION
        </span>
        <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
          Model Evaluation
        </h1>
        <p className="text-sm text-[#A0A0A0] max-w-2xl">
          Benchmark Google Gemini and Groq Vision on identical chart images. Only the rendered
          chart PNG and question are sent to each model — never the underlying structured dataset.
        </p>
      </div>

      {/* Provider Mode Selector */}
      <div className="inline-flex flex-wrap rounded-lg border border-[#242424] bg-[#0B0B0B] p-1 gap-1">
        {[
          { id: "gemini" as EvalMode, label: "Google Gemini" },
          { id: "groq" as EvalMode, label: "Groq Vision" },
          { id: "both" as EvalMode, label: "Compare Both (Head-to-Head)" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setEvalMode(tab.id)}
            className={`rounded-md px-4 py-2 text-xs font-medium transition-colors cursor-pointer ${
              evalMode === tab.id
                ? "bg-[#F5F5F5] text-[#050505]"
                : "text-[#A0A0A0] hover:text-[#F5F5F5]"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Session API key inputs (shown only if no server key is active for a provider) */}
      {((needsGemini && !geminiServerReady) || (needsGroq && !groqServerReady)) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {needsGemini && !geminiServerReady && (
            <div className="rounded-xl border border-amber-500/30 bg-[#111111] p-5 space-y-3">
              <div className="flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-[#A3E635]" />
                <span className="text-xs font-semibold text-[#F5F5F5]">
                  Session Gemini API Key
                </span>
              </div>
              <input
                type="password"
                placeholder="Paste Gemini API key..."
                value={sessionGeminiKey}
                onChange={(e) =>
                  updateKey("visiobench_session_api_key", setSessionGeminiKey, e.target.value)
                }
                className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
              />
            </div>
          )}

          {needsGroq && !groqServerReady && (
            <div className="rounded-xl border border-amber-500/30 bg-[#111111] p-5 space-y-3">
              <div className="flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-[#A3E635]" />
                <span className="text-xs font-semibold text-[#F5F5F5]">
                  Session Groq API Key
                </span>
              </div>
              <input
                type="password"
                placeholder="gsk_..."
                value={sessionGroqKey}
                onChange={(e) =>
                  updateKey("visiobench_session_groq_key", setSessionGroqKey, e.target.value)
                }
                className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
              />
            </div>
          )}
        </div>
      )}

      {/* Configuration Form */}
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

          {needsGemini && (
            <>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                    Gemini Model
                  </label>
                  <button
                    type="button"
                    onClick={() => handleRefreshModels("gemini")}
                    disabled={refreshingGemini}
                    className="inline-flex items-center gap-1 font-mono-tech text-[10px] text-[#A3E635] hover:underline disabled:opacity-50 cursor-pointer"
                  >
                    <RefreshCw className={`w-2.5 h-2.5 ${refreshingGemini ? "animate-spin" : ""}`} />
                    Discover Live
                  </button>
                </div>
                <select
                  value={geminiModel}
                  onChange={(e) => setGeminiModel(e.target.value)}
                  className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                >
                  {geminiOptions.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label} ({m.id})
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                  Custom Gemini ID (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. gemini-3.8-flash"
                  value={customGeminiModel}
                  onChange={(e) => setCustomGeminiModel(e.target.value)}
                  className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                />
              </div>
            </>
          )}

          {needsGroq && (
            <>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0] whitespace-nowrap">
                    Groq Model
                  </label>
                  <button
                    type="button"
                    onClick={() => handleRefreshModels("groq")}
                    disabled={refreshingGroq}
                    className="inline-flex items-center gap-1 font-mono-tech text-[10px] text-[#A3E635] hover:underline disabled:opacity-50 cursor-pointer whitespace-nowrap"
                  >
                    <RefreshCw className={`w-2.5 h-2.5 ${refreshingGroq ? "animate-spin" : ""}`} />
                    Discover Live
                  </button>
                </div>
                <select
                  value={groqModel}
                  onChange={(e) => setGroqModel(e.target.value)}
                  className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                >
                  {groqOptions.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label} ({m.id})
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                  Custom Groq ID (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. qwen/qwen3.8-27b"
                  value={customGroqModel}
                  onChange={(e) => setCustomGroqModel(e.target.value)}
                  className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                />
              </div>
            </>
          )}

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
              Questions are batched per chart for speed; 0ms recommended (auto-paces rate limits).
            </p>
          </div>

          <div className="lg:col-span-2 flex justify-end">
            <button
              type="submit"
              disabled={starting || anyRunning || batches.length === 0 || !requiredKeysReady}
              className="inline-flex items-center gap-2 rounded-md bg-[#F5F5F5] px-5 py-2.5 text-xs font-semibold text-[#050505] hover:bg-[#A3E635] disabled:opacity-50 transition-colors cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              {anyRunning
                ? "Evaluation Running..."
                : evalMode === "both"
                ? `Compare ${effectiveGemini} vs ${effectiveGroq}`
                : evalMode === "groq"
                ? `Run Groq Benchmark (${effectiveGroq})`
                : `Run Gemini Benchmark (${effectiveGemini})`}
            </button>
          </div>
        </div>

        {!requiredKeysReady && (
          <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300 flex items-center gap-2">
            <Terminal className="w-3.5 h-3.5 shrink-0" />
            Provide the required provider API key above before starting the benchmark.
          </div>
        )}

        {error && (
          <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
            {error}
          </div>
        )}
      </form>

      {/* Head-to-head comparison reveals final scores only once BOTH runs finish */}
      {activeRuns.length === 2 && (
        <div className="rounded-xl border border-[#262626] bg-[#111111] p-6 space-y-4">
          <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
            {anyRunning
              ? "Head-to-Head Scan in Progress (Results Held Until Complete)"
              : "Head-to-Head Comparison (Same Dataset Batch)"}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {activeRuns.map((run) => {
              const pct =
                run.total_questions > 0
                  ? Math.round((run.completed_questions / run.total_questions) * 100)
                  : 0;
              return (
                <div
                  key={run.run_id}
                  className="rounded-lg border border-[#222222] bg-[#0B0B0B] p-4 space-y-2.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono-tech text-xs font-semibold text-[#F5F5F5]">
                      {run.model_name}
                    </span>
                    <StatusBadge status={run.status} />
                  </div>
                  {anyRunning ? (
                    <div className="space-y-2 pt-1">
                      <div className="flex items-center justify-between font-mono-tech text-[11px] text-[#A0A0A0]">
                        <span>
                          {run.status === "running"
                            ? run.charts_total
                              ? `Scanning charts: ${run.charts_completed ?? 0} / ${run.charts_total}`
                              : `Scanning questions: ${run.completed_questions} / ${run.total_questions}`
                            : "Scan complete — awaiting partner model..."}
                        </span>
                        <span>{pct}%</span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-[#1C1C1C] overflow-hidden">
                        <div
                          className="h-full bg-[#A3E635] transition-all duration-300"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  ) : (
                    <div className="grid grid-cols-3 gap-2 pt-1">
                      <div>
                        <div className="font-mono-tech text-[10px] text-[#656565]">ACCURACY</div>
                        <div className="font-display text-xl font-bold text-[#A3E635]">
                          {run.metrics?.overall_accuracy != null
                            ? `${run.metrics.overall_accuracy.toFixed(1)}%`
                            : "—"}
                        </div>
                      </div>
                      <div>
                        <div className="font-mono-tech text-[10px] text-[#656565]">VALID</div>
                        <div className="font-display text-xl font-bold text-[#F5F5F5]">
                          {run.metrics?.correct_count ?? 0}/{run.metrics?.evaluated_valid ?? 0}
                        </div>
                      </div>
                      <div>
                        <div className="font-mono-tech text-[10px] text-[#656565]">LATENCY</div>
                        <div className="font-display text-xl font-bold text-[#F5F5F5]">
                          {run.metrics?.avg_latency_ms != null
                            ? `${run.metrics.avg_latency_ms.toFixed(0)}ms`
                            : "—"}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Detailed run panels: hide metrics & per-question rows while scanning all charts */}
      {activeRuns.map((activeRun) => {
        const isScanning = activeRun.status === "running";
        const progressPct =
          activeRun.total_questions > 0
            ? Math.round((activeRun.completed_questions / activeRun.total_questions) * 100)
            : 0;
        const holdForBoth = activeRuns.length === 2 && anyRunning;
        return (
          <div
            key={activeRun.run_id}
            className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-3">
                  <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
                    Run <span className="font-mono-tech">{activeRun.run_id}</span>
                  </h2>
                  <StatusBadge status={activeRun.status} />
                </div>
                <p className="text-xs text-[#A0A0A0] mt-0.5">
                  Provider: {(activeRun.provider || "gemini").toUpperCase()} · Model:{" "}
                  {activeRun.model_name} · Batch: {activeRun.batch_id}
                </p>
              </div>
              <div className="font-mono-tech text-xs text-[#F5F5F5]">
                {activeRun.charts_total ? (
                  <>
                    Charts {activeRun.charts_completed ?? 0} / {activeRun.charts_total} ·{" "}
                  </>
                ) : null}
                {activeRun.completed_questions} / {activeRun.total_questions} ({progressPct}%)
              </div>
            </div>

            <div className="h-2 w-full rounded-full bg-[#1C1C1C] overflow-hidden">
              <div
                className="h-full bg-[#A3E635] transition-all duration-300"
                style={{ width: `${progressPct}%` }}
              />
            </div>

            {(isScanning || holdForBoth) ? (
              <div className="rounded-lg border border-[#222222] bg-[#0B0B0B] p-4 text-xs text-[#A0A0A0]">
                {isScanning
                  ? "Scanning all charts in this batch... Final accuracy, latency, and all question results will appear together once every chart is processed."
                  : "All charts scanned for this model. Waiting for partner model to finish before showing complete comparison results..."}
              </div>
            ) : (
              <>
                {activeRun.error_summary && (
                  <div className="rounded-md border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-300 flex items-start gap-2">
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                    <div>
                      <span className="font-semibold text-[#F5F5F5]">Provider halted early:</span>{" "}
                      {activeRun.error_summary}
                    </div>
                  </div>
                )}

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
                  <div className="overflow-x-auto max-h-80">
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
                            <td className="py-2.5 pr-3 font-mono-tech text-[#D4D4D4]">
                              {r.question_id}
                            </td>
                            <td className="py-2.5 pr-3 text-[#A0A0A0]">{r.category}</td>
                            <td className="py-2.5 pr-3 font-mono-tech text-[#F5F5F5]">
                              {r.expected_answer}
                            </td>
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
              </>
            )}
          </div>
        );
      })}
    </div>
  );
};
