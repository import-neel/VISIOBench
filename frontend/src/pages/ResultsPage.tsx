import React, { useEffect, useState } from "react";
import { FileJson, FileSpreadsheet, FileText } from "lucide-react";
import { api } from "../api/client";
import { MetricBar } from "../components/MetricBar";
import { StatusBadge } from "../components/StatusBadge";
import type { BenchmarkRun, RunSummary } from "../types";

interface ResultsPageProps {
  runs: RunSummary[];
  initialRunId?: string | null;
}

export const ResultsPage: React.FC<ResultsPageProps> = ({ runs, initialRunId }) => {
  const [selectedRunId, setSelectedRunId] = useState<string>(initialRunId || runs[0]?.run_id || "");
  const [runDetail, setRunDetail] = useState<BenchmarkRun | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [loading, setLoading] = useState(false);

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
    setLoading(true);
    api
      .getEvaluation(selectedRunId)
      .then(setRunDetail)
      .catch(() => setRunDetail(null))
      .finally(() => setLoading(false));
  }, [selectedRunId]);

  if (runs.length === 0) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            STAGE 03 // BENCHMARK METRICS
          </span>
          <h1 className="font-display text-3xl font-bold text-[#F5F5F5]">Results</h1>
        </div>
        <div className="rounded-xl border border-dashed border-[#262626] bg-[#0B0B0B] p-12 text-center space-y-2">
          <p className="text-sm font-medium text-[#E5E5E5]">No evaluation results available yet.</p>
          <p className="text-xs text-[#A0A0A0]">
            Run an evaluation on the Model Evaluation page to view accuracy breakdowns, latency
            distributions, and downloadable reports.
          </p>
        </div>
      </div>
    );
  }

  const m = runDetail?.metrics;
  const filteredResults = (runDetail?.results ?? []).filter((r) =>
    statusFilter === "all" ? true : r.status === statusFilter
  );

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Header + Run selector + Exports */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-[#1E1E1E] pb-6">
        <div className="space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            STAGE 03 // BENCHMARK METRICS
          </span>
          <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
            Evaluation Results
          </h1>
          <p className="text-xs text-[#A0A0A0]">
            API failures and missing responses are tracked separately and excluded from reasoning
            accuracy.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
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

          {selectedRunId && (
            <>
              <a
                href={api.runCsvUrl(selectedRunId)}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#262626] bg-[#111111] px-3 py-2 text-xs text-[#E5E5E5] hover:border-[#404040]"
              >
                <FileSpreadsheet className="w-3.5 h-3.5 text-[#A3E635]" /> CSV
              </a>
              <a
                href={api.runJsonUrl(selectedRunId)}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#262626] bg-[#111111] px-3 py-2 text-xs text-[#E5E5E5] hover:border-[#404040]"
              >
                <FileJson className="w-3.5 h-3.5" /> JSON
              </a>
              <a
                href={api.runReportUrl(selectedRunId)}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#262626] bg-[#111111] px-3 py-2 text-xs text-[#E5E5E5] hover:border-[#404040]"
              >
                <FileText className="w-3.5 h-3.5" /> Report (.md)
              </a>
            </>
          )}
        </div>
      </div>

      {loading || !m ? (
        <div className="text-xs text-[#A0A0A0]">Loading evaluation metrics...</div>
      ) : (
        <>
          {/* Multi-model comparison table when 2+ runs exist */}
          {runs.length >= 2 && (
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-semibold text-[#F5F5F5]">
                  Model Comparison Across Runs
                </h2>
                <span className="font-mono-tech text-[10px] text-[#656565]">
                  CLICK A ROW TO INSPECT
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#222222] font-mono-tech text-[10px] uppercase text-[#656565]">
                      <th className="py-2 pr-3">Run ID</th>
                      <th className="py-2 pr-3">Provider</th>
                      <th className="py-2 pr-3">Model</th>
                      <th className="py-2 pr-3">Batch</th>
                      <th className="py-2 pr-3">Valid / Total</th>
                      <th className="py-2 pr-3">Accuracy</th>
                      <th className="py-2">Avg Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1A1A1A]">
                    {runs.slice(0, 8).map((r) => {
                      const active = r.run_id === selectedRunId;
                      return (
                        <tr
                          key={r.run_id}
                          onClick={() => setSelectedRunId(r.run_id)}
                          className={`cursor-pointer transition-colors ${
                            active ? "bg-[#171717]" : "hover:bg-[#161616]/60"
                          }`}
                        >
                          <td className="py-2.5 pr-3 font-mono-tech text-[#E5E5E5]">{r.run_id}</td>
                          <td className="py-2.5 pr-3 font-mono-tech uppercase text-[10px] text-[#A0A0A0]">
                            {r.provider ||
                              (/qwen|groq|llama-4|muse/i.test(r.model_name) ? "groq" : "gemini")}
                          </td>
                          <td className="py-2.5 pr-3 text-[#F5F5F5] font-medium">{r.model_name}</td>
                          <td className="py-2.5 pr-3 font-mono-tech text-[#656565]">{r.batch_id}</td>
                          <td className="py-2.5 pr-3 font-mono-tech text-[#A0A0A0]">
                            {r.evaluated_valid}/{r.total_questions}
                          </td>
                          <td className="py-2.5 pr-3 font-mono-tech font-semibold text-[#A3E635]">
                            {r.overall_accuracy !== null ? `${r.overall_accuracy.toFixed(1)}%` : "N/A"}
                          </td>
                          <td className="py-2.5 font-mono-tech text-[#A0A0A0]">
                            {r.avg_latency_ms !== null ? `${r.avg_latency_ms.toFixed(0)} ms` : "N/A"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Summary KPI strip */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-4 space-y-1">
              <div className="font-mono-tech text-[10px] text-[#656565]">OVERALL ACCURACY</div>
              <div className="font-display text-2xl font-bold text-[#A3E635]">
                {m.overall_accuracy !== null ? `${m.overall_accuracy.toFixed(1)}%` : "N/A"}
              </div>
            </div>
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-4 space-y-1">
              <div className="font-mono-tech text-[10px] text-[#656565]">VALID EVALUATED</div>
              <div className="font-display text-2xl font-bold text-[#F5F5F5]">
                {m.evaluated_valid}
                <span className="text-xs font-normal text-[#656565]">/{m.total_questions}</span>
              </div>
            </div>
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-4 space-y-1">
              <div className="font-mono-tech text-[10px] text-[#656565]">CORRECT</div>
              <div className="font-display text-2xl font-bold text-[#F5F5F5]">
                {m.correct_count}
              </div>
            </div>
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-4 space-y-1">
              <div className="font-mono-tech text-[10px] text-[#656565]">INCORRECT</div>
              <div className="font-display text-2xl font-bold text-red-400">
                {m.incorrect_count}
              </div>
            </div>
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-4 space-y-1">
              <div className="font-mono-tech text-[10px] text-[#656565]">API / MISSING</div>
              <div className="font-display text-2xl font-bold text-amber-300">
                {m.api_error_count + m.missing_response_count}
              </div>
            </div>
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-4 space-y-1">
              <div className="font-mono-tech text-[10px] text-[#656565]">AVG LATENCY</div>
              <div className="font-display text-2xl font-bold text-[#F5F5F5]">
                {m.avg_latency_ms !== null ? `${m.avg_latency_ms.toFixed(0)}ms` : "N/A"}
              </div>
              <div className="font-mono-tech text-[10px] text-[#656565]">
                {m.min_latency_ms !== null && m.max_latency_ms !== null
                  ? `${m.min_latency_ms.toFixed(0)}–${m.max_latency_ms.toFixed(0)} ms`
                  : "—"}
              </div>
            </div>
          </div>

          {/* Breakdowns */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-semibold text-[#F5F5F5]">
                  Accuracy by Question Category
                </h2>
                <span className="font-mono-tech text-[10px] text-[#656565]">5 CATEGORIES</span>
              </div>
              <div className="space-y-4">
                {m.by_category.map((row) => (
                  <MetricBar
                    key={row.category}
                    label={row.category}
                    value={row.accuracy}
                    subtitle={`${row.correct}/${row.evaluated} valid`}
                    highlight={(row.accuracy ?? 0) >= 80}
                  />
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-semibold text-[#F5F5F5]">
                  Accuracy by Chart Type
                </h2>
                <span className="font-mono-tech text-[10px] text-[#656565]">VISUAL MODALITY</span>
              </div>
              <div className="space-y-4">
                {m.by_chart_type.map((row) => (
                  <MetricBar
                    key={row.chart_type}
                    label={row.chart_type}
                    value={row.accuracy}
                    subtitle={`${row.correct}/${row.evaluated} · ${
                      row.avg_latency_ms !== null ? `${row.avg_latency_ms.toFixed(0)}ms` : "N/A"
                    }`}
                    highlight={(row.accuracy ?? 0) >= 80}
                  />
                ))}
              </div>
            </div>
          </div>

          {/* Detailed results table */}
          <div className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-display text-base font-semibold text-[#F5F5F5]">
                Detailed Per-Question Ledger ({filteredResults.length})
              </h2>
              <div className="flex items-center gap-2 text-xs">
                {["all", "correct", "incorrect", "api_error", "missing_response"].map((st) => (
                  <button
                    key={st}
                    onClick={() => setStatusFilter(st)}
                    className={`rounded px-2.5 py-1 font-mono-tech text-[10px] uppercase cursor-pointer ${
                      statusFilter === st
                        ? "bg-[#F5F5F5] text-[#050505]"
                        : "border border-[#262626] bg-[#0B0B0B] text-[#A0A0A0]"
                    }`}
                  >
                    {st.replace(/_/g, " ")}
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#222222] font-mono-tech text-[10px] uppercase text-[#656565]">
                    <th className="py-2.5 pr-3">ID</th>
                    <th className="py-2.5 pr-3">Chart</th>
                    <th className="py-2.5 pr-3">Category</th>
                    <th className="py-2.5 pr-3">Question</th>
                    <th className="py-2.5 pr-3">Expected</th>
                    <th className="py-2.5 pr-3">Predicted</th>
                    <th className="py-2.5 pr-3">Status</th>
                    <th className="py-2.5">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1A1A1A]">
                  {filteredResults.map((r) => (
                    <tr key={r.question_id} className="align-top hover:bg-[#161616]/60">
                      <td className="py-3 pr-3 font-mono-tech text-[#D4D4D4] whitespace-nowrap">
                        {r.question_id}
                      </td>
                      <td className="py-3 pr-3 font-mono-tech text-[#A0A0A0]">{r.chart_type}</td>
                      <td className="py-3 pr-3 text-[#A0A0A0] whitespace-nowrap">{r.category}</td>
                      <td className="py-3 pr-3 text-[#E5E5E5] min-w-[220px]">{r.question_text}</td>
                      <td className="py-3 pr-3 font-mono-tech text-[#A3E635]">{r.expected_answer}</td>
                      <td className="py-3 pr-3 font-mono-tech text-[#F5F5F5]">
                        {r.parsed_model_answer || r.error_message || "—"}
                      </td>
                      <td className="py-3 pr-3">
                        <StatusBadge status={r.status} />
                      </td>
                      <td className="py-3 font-mono-tech text-[#A0A0A0] whitespace-nowrap">
                        {r.latency_ms !== null ? `${r.latency_ms.toFixed(0)} ms` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
