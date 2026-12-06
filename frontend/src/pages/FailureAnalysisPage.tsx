import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { BenchmarkRun, RunSummary } from "../types";

interface FailureAnalysisPageProps {
  runs: RunSummary[];
  cachedRuns?: Record<string, BenchmarkRun>;
}

export const FailureAnalysisPage: React.FC<FailureAnalysisPageProps> = ({ runs, cachedRuns }) => {
  const [selectedRunId, setSelectedRunId] = useState<string>(runs[0]?.run_id || "");
  const [runDetail, setRunDetail] = useState<BenchmarkRun | null>(null);

  useEffect(() => {
    if (!selectedRunId && runs.length > 0) {
      setSelectedRunId(runs[0].run_id);
    }
  }, [runs, selectedRunId]);

  useEffect(() => {
    if (!selectedRunId) {
      setRunDetail(null);
      return;
    }
    const cached = cachedRuns?.[selectedRunId];
    if (cached) {
      setRunDetail(cached);
    }
    api
      .getEvaluation(selectedRunId)
      .then(setRunDetail)
      .catch(() => {
        if (!cached) setRunDetail(null);
      });
  }, [selectedRunId, cachedRuns]);

  if (runs.length === 0) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            STAGE 04 // DIAGNOSTICS
          </span>
          <h1 className="font-display text-3xl font-bold text-[#F5F5F5]">Failure Analysis</h1>
        </div>
        <div className="rounded-xl border border-dashed border-[#262626] bg-[#0B0B0B] p-12 text-center text-xs text-[#A0A0A0]">
          Run an evaluation first to inspect real visual reasoning errors and observed failure
          patterns.
        </div>
      </div>
    );
  }

  const incorrectItems = (runDetail?.results ?? []).filter((r) => r.status === "incorrect");
  const apiErrors = (runDetail?.results ?? []).filter(
    (r) => r.status === "api_error" || r.status === "missing_response"
  );
  const patterns = runDetail?.metrics?.failure_patterns ?? [];

  return (
    <div className="space-y-8 animate-fade-in">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-[#1E1E1E] pb-6">
        <div className="space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            STAGE 04 // ERROR DIAGNOSTICS
          </span>
          <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
            Failure Analysis
          </h1>
          <p className="text-sm text-[#A0A0A0]">
            Every incorrect answer paired with its chart image, independent ground truth, raw model
            output, and mismatch diagnosis.
          </p>
        </div>

        <select
          value={selectedRunId}
          onChange={(e) => setSelectedRunId(e.target.value)}
          className="rounded-md border border-[#262626] bg-[#111111] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5]"
        >
          {runs.map((r) => (
            <option key={r.run_id} value={r.run_id}>
              {r.run_id} · {r.model_name}
            </option>
          ))}
        </select>
      </div>

      <div className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-4">
        <h2 className="font-display text-base font-semibold text-[#F5F5F5]">
          Observed Failure Patterns (Actual Evaluation Data)
        </h2>
        {patterns.length === 0 ? (
          <div className="flex items-center gap-2.5 text-xs text-[#A3E635]">
            <CheckCircle2 className="w-4 h-4" />
            Zero incorrect reasoning answers were recorded in this run.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {patterns.map((p) => (
              <div
                key={p.pattern}
                className="rounded-lg border border-[#242424] bg-[#0B0B0B] p-4 space-y-1.5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-xs font-semibold text-red-400">
                    {p.pattern.replace(/_/g, " ")}
                  </span>
                  <span className="font-mono-tech text-xs text-[#F5F5F5]">{p.count} cases</span>
                </div>
                <p className="text-xs text-[#A0A0A0]">{p.description}</p>
                <p className="font-mono-tech text-[10px] text-[#656565]">
                  Examples: {p.example_question_ids.join(", ")}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>

      {incorrectItems.length > 0 && (
        <div className="space-y-4">
          <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
            Incorrect Answers ({incorrectItems.length})
          </h2>
          <div className="grid grid-cols-1 gap-5">
            {incorrectItems.map((item) => (
              <div
                key={item.question_id}
                className="rounded-xl border border-[#262626] bg-[#111111] p-5 grid grid-cols-1 lg:grid-cols-12 gap-5"
              >
                <div className="lg:col-span-5 rounded-lg border border-[#222222] bg-[#0B0B0B] p-2">
                  {item.image_filename ? (
                    <img
                      src={api.chartUrl(item.image_filename)}
                      alt={item.chart_id}
                      className="w-full rounded object-contain"
                    />
                  ) : (
                    <div className="h-44 flex items-center justify-center text-xs text-[#656565]">
                      Chart image unavailable
                    </div>
                  )}
                </div>

                <div className="lg:col-span-7 flex flex-col justify-between space-y-4">
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono-tech text-xs text-[#A0A0A0]">
                          {item.question_id}
                        </span>
                        <span className="font-mono-tech text-[10px] uppercase rounded border border-[#2A2A2A] bg-[#171717] px-2 py-0.5 text-[#D4D4D4]">
                          {item.category}
                        </span>
                        <span className="font-mono-tech text-[10px] uppercase rounded border border-[#2A2A2A] bg-[#171717] px-2 py-0.5 text-[#A0A0A0]">
                          {item.chart_type}
                        </span>
                      </div>
                      <StatusBadge status="incorrect" />
                    </div>

                    <p className="text-sm font-medium text-[#F5F5F5]">{item.question_text}</p>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="rounded-lg border border-[#A3E635]/25 bg-[#0B0B0B] p-3">
                        <div className="font-mono-tech text-[10px] text-[#656565]">
                          EXPECTED GROUND TRUTH
                        </div>
                        <div className="font-mono-tech text-base font-semibold text-[#A3E635] mt-0.5">
                          {item.expected_answer}
                          {item.unit ? ` ${item.unit}` : ""}
                        </div>
                        <div className="font-mono-tech text-[10px] text-[#656565] mt-1">
                          {item.computation_trace}
                        </div>
                      </div>

                      <div className="rounded-lg border border-red-500/25 bg-[#0B0B0B] p-3">
                        <div className="font-mono-tech text-[10px] text-[#656565]">
                          AI PARSED ANSWER
                        </div>
                        <div className="font-mono-tech text-base font-semibold text-red-400 mt-0.5">
                          {item.parsed_model_answer || "—"}
                        </div>
                        {item.numeric_error !== null && (
                          <div className="font-mono-tech text-[10px] text-[#A0A0A0] mt-1">
                            Numeric delta: {item.numeric_error > 0 ? "+" : ""}
                            {item.numeric_error}
                          </div>
                        )}
                      </div>
                    </div>

                    {item.mismatch_reason && (
                      <div className="rounded-lg border border-[#222222] bg-[#0B0B0B] p-3 text-xs text-[#D4D4D4]">
                        <span className="font-mono-tech text-[10px] uppercase text-red-400 mr-2">
                          DIAGNOSIS:
                        </span>
                        {item.mismatch_reason}
                      </div>
                    )}
                  </div>

                  <div className="rounded-lg border border-[#1E1E1E] bg-[#070707] p-3">
                    <div className="font-mono-tech text-[10px] uppercase text-[#656565] mb-1">
                      RAW MODEL RESPONSE
                    </div>
                    <pre className="whitespace-pre-wrap font-mono-tech text-[11px] text-[#A0A0A0]">
                      {item.raw_model_response}
                    </pre>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {apiErrors.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-[#111111] p-6 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-300">
            <AlertTriangle className="w-4 h-4" />
            Separated API / Transport Errors ({apiErrors.length} — Not Counted as Reasoning Failures)
          </div>
          <div className="space-y-2">
            {apiErrors.map((e) => (
              <div
                key={e.question_id}
                className="rounded border border-[#242424] bg-[#0B0B0B] p-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <span className="font-mono-tech text-[#F5F5F5]">{e.question_id}</span>
                <span className="font-mono-tech text-amber-300">{e.error_message}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
