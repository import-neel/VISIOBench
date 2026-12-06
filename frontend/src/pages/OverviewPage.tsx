import React, { useState } from "react";
import { ArrowRight, BarChart3, Layers, Play, RotateCcw, Sparkles } from "lucide-react";
import type { OverviewResponse } from "../types";
import type { PageId } from "../components/SidebarNav";
import { StatusBadge } from "../components/StatusBadge";

interface OverviewPageProps {
  overview: OverviewResponse | null;
  loading: boolean;
  onNavigate: (page: PageId) => void;
  onQuickGenerate: () => void;
  generatingQuick: boolean;
  onResetWorkspace: () => Promise<void>;
  resettingWorkspace: boolean;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  overview,
  loading,
  onNavigate,
  onQuickGenerate,
  generatingQuick,
  onResetWorkspace,
  resettingWorkspace,
}) => {
  const [confirmReset, setConfirmReset] = useState(false);

  const latest = overview?.latest_run ?? null;
  const accuracyDisplay =
    latest && latest.overall_accuracy !== null
      ? `${latest.overall_accuracy.toFixed(1)}%`
      : "—";

  const hasRecords =
    (overview?.total_charts ?? 0) > 0 ||
    (overview?.total_questions ?? 0) > 0 ||
    (overview?.recent_runs.length ?? 0) > 0;

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#1E1E1E] pb-6">
        <div className="space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            OVERVIEW // PLATFORM TELEMETRY
          </span>
          <h1 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-[#F5F5F5]">
            Benchmark Workbench
          </h1>
          <p className="text-sm text-[#A0A0A0] max-w-2xl">
            VISIOBENCH evaluates multimodal AI models on visual chart understanding using
            reproducible synthetic charts, deterministic ground-truth verification, and automated
            failure analysis.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={onQuickGenerate}
            disabled={generatingQuick}
            className="inline-flex items-center gap-2 rounded-md bg-[#F5F5F5] px-4 py-2.5 text-xs font-semibold text-[#050505] hover:bg-[#A3E635] disabled:opacity-50 transition-colors cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {generatingQuick ? "Generating Benchmark..." : "Generate New Benchmark"}
          </button>
          <button
            onClick={() => onNavigate("evaluate")}
            className="inline-flex items-center gap-2 rounded-md border border-[#262626] bg-[#111111] px-4 py-2.5 text-xs font-medium text-[#F5F5F5] hover:border-[#404040] transition-colors cursor-pointer"
          >
            <Play className="w-3.5 h-3.5 text-[#A3E635]" />
            Run Model Evaluation
          </button>
          {hasRecords && !confirmReset && (
            <button
              onClick={() => setConfirmReset(true)}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#262626] bg-[#111111] px-3.5 py-2.5 text-xs font-medium text-[#A0A0A0] hover:border-red-500/40 hover:text-red-300 transition-colors cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset Records
            </button>
          )}
        </div>
      </div>

      {/* Inline confirmation banner for Reset Records */}
      {confirmReset && (
        <div className="rounded-xl border border-red-500/35 bg-red-500/10 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-xs text-red-200">
            <span className="font-semibold text-[#F5F5F5]">Reset all workspace records?</span>{" "}
            This deletes all generated chart PNGs, datasets, questions, and evaluation runs in your
            current account workspace so you can start fresh from zero.
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => setConfirmReset(false)}
              disabled={resettingWorkspace}
              className="rounded-md border border-[#2E2E2E] bg-[#111111] px-3 py-1.5 text-xs text-[#D4D4D4] hover:text-[#F5F5F5] cursor-pointer"
            >
              Cancel
            </button>
            <button
              onClick={async () => {
                await onResetWorkspace();
                setConfirmReset(false);
              }}
              disabled={resettingWorkspace}
              className="rounded-md bg-red-500 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-red-400 disabled:opacity-50 cursor-pointer"
            >
              {resettingWorkspace ? "Resetting..." : "Confirm Reset"}
            </button>
          </div>
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-2">
          <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
            GENERATED CHARTS
          </div>
          <div className="font-display text-3xl font-bold text-[#F5F5F5]">
            {loading ? "..." : overview?.total_charts ?? 0}
          </div>
          <div className="text-xs text-[#A0A0A0]">
            Across {overview?.total_batches ?? 0} reproducible batch(es)
          </div>
        </div>

        <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-2">
          <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
            GENERATED QUESTIONS
          </div>
          <div className="font-display text-3xl font-bold text-[#F5F5F5]">
            {loading ? "..." : overview?.total_questions ?? 0}
          </div>
          <div className="text-xs text-[#A0A0A0]">
            With independent NumPy/Pandas ground truth
          </div>
        </div>

        <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-2">
          <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
            EVALUATED QUESTIONS
          </div>
          <div className="font-display text-3xl font-bold text-[#F5F5F5]">
            {loading ? "..." : overview?.total_evaluated_questions ?? 0}
          </div>
          <div className="text-xs text-[#A0A0A0]">
            {latest ? `Latest model: ${latest.model_name}` : "No evaluations completed yet"}
          </div>
        </div>

        <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-2">
          <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
            LATEST ACCURACY
          </div>
          <div className="font-display text-3xl font-bold text-[#A3E635]">
            {loading ? "..." : accuracyDisplay}
          </div>
          <div className="text-xs text-[#A0A0A0]">
            {latest
              ? `${latest.evaluated_valid} valid / ${latest.api_error_count} API errors`
              : "Awaiting first real model run"}
          </div>
        </div>
      </div>

      {/* Latest Evaluation Status + Quick Workflow Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
                Recent Benchmark Activity
              </h2>
              <p className="text-xs text-[#A0A0A0]">
                Every recorded run stores full configuration, raw responses, and ground-truth diffs.
              </p>
            </div>
            {latest && <StatusBadge status={latest.status} />}
          </div>

          {!overview || overview.recent_runs.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#2A2A2A] bg-[#0B0B0B] p-8 text-center space-y-3">
              <p className="text-sm font-medium text-[#E5E5E5]">
                No AI model evaluations have been executed yet.
              </p>
              <p className="text-xs text-[#A0A0A0] max-w-md mx-auto">
                VISIOBENCH never fabricates evaluation scores. Generate a synthetic chart batch
                and run a live evaluation with your Gemini API key to inspect model accuracy and
                failure diagnostics.
              </p>
              <div className="pt-2 flex flex-wrap justify-center gap-3">
                <button
                  onClick={() => onNavigate("datasets")}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[#2E2E2E] bg-[#171717] px-3.5 py-2 text-xs text-[#F5F5F5] hover:border-[#404040] cursor-pointer"
                >
                  <Layers className="w-3.5 h-3.5" /> Configure Dataset
                </button>
                <button
                  onClick={() => onNavigate("evaluate")}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#F5F5F5] px-3.5 py-2 text-xs font-semibold text-[#050505] hover:bg-[#A3E635] cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" /> Go to Model Evaluation
                </button>
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#222222] font-mono-tech text-[10px] uppercase tracking-wider text-[#656565]">
                    <th className="py-2.5 pr-4">Run ID</th>
                    <th className="py-2.5 pr-4">Model</th>
                    <th className="py-2.5 pr-4">Status</th>
                    <th className="py-2.5 pr-4">Valid</th>
                    <th className="py-2.5 pr-4">Accuracy</th>
                    <th className="py-2.5">Avg Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1A1A1A]">
                  {overview.recent_runs.map((run) => (
                    <tr
                      key={run.run_id}
                      onClick={() => onNavigate("results")}
                      className="hover:bg-[#171717]/70 cursor-pointer transition-colors"
                    >
                      <td className="py-3 pr-4 font-mono-tech text-[#E5E5E5]">{run.run_id}</td>
                      <td className="py-3 pr-4 text-[#A0A0A0]">{run.model_name}</td>
                      <td className="py-3 pr-4">
                        <StatusBadge status={run.status} />
                      </td>
                      <td className="py-3 pr-4 font-mono-tech text-[#A0A0A0]">
                        {run.evaluated_valid}/{run.total_questions}
                      </td>
                      <td className="py-3 pr-4 font-mono-tech font-semibold text-[#F5F5F5]">
                        {run.overall_accuracy !== null ? `${run.overall_accuracy.toFixed(1)}%` : "N/A"}
                      </td>
                      <td className="py-3 font-mono-tech text-[#A0A0A0]">
                        {run.avg_latency_ms !== null ? `${run.avg_latency_ms.toFixed(0)} ms` : "N/A"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Pipeline step launcher */}
        <div className="rounded-xl border border-[#222222] bg-[#111111] p-6 flex flex-col justify-between space-y-5">
          <div className="space-y-4">
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
              WORKFLOW STAGES
            </span>
            <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
              End-to-End Pipeline
            </h2>
            <ol className="space-y-3 text-xs">
              {[
                { n: "01", title: "Synthetic Datasets & Charts", page: "datasets" as PageId, desc: "Generate reproducible Bar, Line, Grouped Bar, Pie & Scatter PNGs." },
                { n: "02", title: "Independent Ground Truth", page: "explorer" as PageId, desc: "Verify deterministic Python answers before calling any AI." },
                { n: "03", title: "Multimodal Gemini Eval", page: "evaluate" as PageId, desc: "Send raw chart images + questions via Google Gen AI SDK." },
                { n: "04", title: "Metrics & Failure Analysis", page: "results" as PageId, desc: "Inspect category accuracy, latency, and exact visual errors." },
              ].map((s) => (
                <li
                  key={s.n}
                  onClick={() => onNavigate(s.page)}
                  className="group rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3 hover:border-[#333333] cursor-pointer transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono-tech text-[11px] text-[#A3E635]">{s.n}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-[#656565] group-hover:text-[#F5F5F5] transition-colors" />
                  </div>
                  <div className="font-medium text-[#F5F5F5] mt-1">{s.title}</div>
                  <div className="text-[#A0A0A0] mt-0.5 leading-relaxed">{s.desc}</div>
                </li>
              ))}
            </ol>
          </div>

          <button
            onClick={() => onNavigate("results")}
            className="w-full inline-flex items-center justify-center gap-2 rounded-md border border-[#262626] bg-[#171717] px-3 py-2 text-xs text-[#E5E5E5] hover:border-[#404040] cursor-pointer"
          >
            <BarChart3 className="w-3.5 h-3.5" /> Open Results Dashboard
          </button>
        </div>
      </div>
    </div>
  );
};
