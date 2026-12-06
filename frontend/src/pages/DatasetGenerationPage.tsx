import React, { useState } from "react";
import { Check, Download, Layers, Sparkles, Table as TableIcon } from "lucide-react";
import { api } from "../api/client";
import type { ChartType, ComplexityLevel, DatasetBatch } from "../types";

interface DatasetGenerationPageProps {
  onBatchCreated: (batch: DatasetBatch) => void;
  latestBatch: DatasetBatch | null;
}

const CHART_TYPE_OPTIONS: { id: ChartType; label: string }[] = [
  { id: "bar", label: "Bar Chart" },
  { id: "line", label: "Line Chart" },
  { id: "grouped_bar", label: "Grouped Bar" },
  { id: "pie", label: "Pie Chart" },
  { id: "scatter", label: "Scatter Plot" },
];

export const DatasetGenerationPage: React.FC<DatasetGenerationPageProps> = ({
  onBatchCreated,
  latestBatch,
}) => {
  const [selectedTypes, setSelectedTypes] = useState<ChartType[]>([
    "bar",
    "line",
    "grouped_bar",
    "pie",
    "scatter",
  ]);
  const [numCharts, setNumCharts] = useState(10);
  const [complexity, setComplexity] = useState<ComplexityLevel>("medium");
  const [seed, setSeed] = useState(42);
  const [questionsPerChart, setQuestionsPerChart] = useState(4);
  const [autoPoints, setAutoPoints] = useState(true);
  const [numPoints, setNumPoints] = useState(6);
  const [chartTheme, setChartTheme] = useState<"publication_light" | "editorial_dark">(
    "publication_light"
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeBatch, setActiveBatch] = useState<DatasetBatch | null>(latestBatch);
  const [selectedChartId, setSelectedChartId] = useState<string | null>(
    latestBatch?.datasets[0]?.chart_id ?? null
  );

  const displayBatch = activeBatch || latestBatch;

  const toggleType = (t: ChartType) => {
    setSelectedTypes((prev) => {
      if (prev.includes(t)) {
        return prev.length > 1 ? prev.filter((x) => x !== t) : prev;
      }
      return [...prev, t];
    });
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const batch = await api.generateBatch({
        num_charts: numCharts,
        chart_types: selectedTypes,
        num_points: autoPoints ? null : numPoints,
        complexity,
        seed,
        questions_per_chart: questionsPerChart,
        chart_theme: chartTheme,
      });
      setActiveBatch(batch);
      setSelectedChartId(batch.datasets[0]?.chart_id ?? null);
      onBatchCreated(batch);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate benchmark dataset.");
    } finally {
      setLoading(false);
    }
  };

  const activeDataset =
    displayBatch?.datasets.find((d) => d.chart_id === selectedChartId) ||
    displayBatch?.datasets[0] ||
    null;

  const activeQuestions =
    displayBatch?.questions.filter((q) => q.question.chart_id === activeDataset?.chart_id) || [];

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Header */}
      <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
        <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
          STAGE 01 // SYNTHETIC DATA & CHART ENGINE
        </span>
        <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
          Dataset Generation
        </h1>
        <p className="text-sm text-[#A0A0A0] max-w-2xl">
          Generate reproducible NumPy/Pandas datasets, render crisp Matplotlib charts, automatically
          synthesize 5-category reasoning questions, and compute independent ground truth.
        </p>
      </div>

      {/* Controls Form */}
      <form
        onSubmit={handleGenerate}
        className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-6"
      >
        <div className="space-y-3">
          <label className="block font-mono-tech text-[11px] uppercase tracking-[0.16em] text-[#A0A0A0]">
            Chart Types
          </label>
          <div className="flex flex-wrap gap-2.5">
            {CHART_TYPE_OPTIONS.map((opt) => {
              const checked = selectedTypes.includes(opt.id);
              return (
                <button
                  type="button"
                  key={opt.id}
                  onClick={() => toggleType(opt.id)}
                  className={`inline-flex items-center gap-2 rounded-md border px-3.5 py-2 text-xs font-medium transition-colors cursor-pointer ${
                    checked
                      ? "border-[#A3E635]/50 bg-[#A3E635]/10 text-[#F5F5F5]"
                      : "border-[#262626] bg-[#0B0B0B] text-[#A0A0A0] hover:border-[#3A3A3A]"
                  }`}
                >
                  <span
                    className={`flex h-3.5 w-3.5 items-center justify-center rounded-xs border ${
                      checked ? "border-[#A3E635] bg-[#A3E635] text-[#050505]" : "border-[#404040]"
                    }`}
                  >
                    {checked && <Check className="w-2.5 h-2.5 stroke-[3]" />}
                  </span>
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Number of Charts
            </label>
            <input
              type="number"
              min={1}
              max={50}
              value={numCharts}
              onChange={(e) => setNumCharts(Number(e.target.value))}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Questions / Chart
            </label>
            <input
              type="number"
              min={1}
              max={6}
              value={questionsPerChart}
              onChange={(e) => setQuestionsPerChart(Number(e.target.value))}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Complexity
            </label>
            <select
              value={complexity}
              onChange={(e) => setComplexity(e.target.value as ComplexityLevel)}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            >
              <option value="low">Low (4-5 pts, clean steps)</option>
              <option value="medium">Medium (6-8 pts, integers)</option>
              <option value="high">High (8-11 pts, decimals)</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Random Seed
            </label>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value))}
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
              Chart Theme
            </label>
            <select
              value={chartTheme}
              onChange={(e) =>
                setChartTheme(e.target.value as "publication_light" | "editorial_dark")
              }
              className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
            >
              <option value="publication_light">Publication Light</option>
              <option value="editorial_dark">Editorial Dark</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-[#1E1E1E]">
          <div className="flex items-center gap-4 text-xs text-[#A0A0A0]">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoPoints}
                onChange={(e) => setAutoPoints(e.target.checked)}
                className="accent-[#A3E635]"
              />
              Auto data points per complexity
            </label>
            {!autoPoints && (
              <div className="inline-flex items-center gap-2">
                <span>Points:</span>
                <input
                  type="number"
                  min={3}
                  max={12}
                  value={numPoints}
                  onChange={(e) => setNumPoints(Number(e.target.value))}
                  className="w-16 rounded border border-[#262626] bg-[#0B0B0B] px-2 py-1 text-xs text-[#F5F5F5]"
                />
              </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            {displayBatch && (
              <a
                href={api.batchZipUrl(displayBatch.batch_id)}
                className="inline-flex items-center gap-2 rounded-md border border-[#262626] bg-[#171717] px-3.5 py-2 text-xs text-[#E5E5E5] hover:border-[#404040]"
              >
                <Download className="w-3.5 h-3.5" />
                Export ZIP Bundle
              </a>
            )}
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-md bg-[#F5F5F5] px-5 py-2 text-xs font-semibold text-[#050505] hover:bg-[#A3E635] disabled:opacity-50 transition-colors cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {loading
                ? "Generating Charts & Ground Truth..."
                : `Generate ${numCharts} Charts (~${numCharts * questionsPerChart} Qs)`}
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
            {error}
          </div>
        )}
      </form>

      {/* Generated Output Preview */}
      {displayBatch ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
                Batch <span className="font-mono-tech text-[#A3E635]">{displayBatch.batch_id}</span>
              </h2>
              <p className="text-xs text-[#A0A0A0]">
                {displayBatch.num_charts} charts · {displayBatch.questions.length} generated questions
                · Seed {displayBatch.seed} · Complexity {displayBatch.complexity}
              </p>
            </div>
          </div>

          {/* Thumbnail selector strip */}
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 gap-3">
            {displayBatch.datasets.map((ds) => {
              const active = ds.chart_id === activeDataset?.chart_id;
              return (
                <button
                  key={ds.chart_id}
                  onClick={() => setSelectedChartId(ds.chart_id)}
                  className={`text-left rounded-lg border p-2 transition-all cursor-pointer ${
                    active
                      ? "border-[#A3E635] bg-[#171717]"
                      : "border-[#222222] bg-[#111111] hover:border-[#383838]"
                  }`}
                >
                  <div className="aspect-[16/10] w-full overflow-hidden rounded bg-[#0A0A0A] mb-2">
                    <img
                      src={api.chartUrl(ds.image_filename)}
                      alt={ds.title}
                      className="w-full h-full object-contain"
                    />
                  </div>
                  <div className="font-mono-tech text-[10px] text-[#F5F5F5] truncate">
                    {ds.chart_type.toUpperCase()}
                  </div>
                  <div className="text-[11px] text-[#A0A0A0] truncate">{ds.title}</div>
                </button>
              );
            })}
          </div>

          {/* Active chart detail + dataset table + GT questions */}
          {activeDataset && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-6 rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-[11px] text-[#A3E635]">
                    {activeDataset.chart_id}
                  </span>
                  <span className="font-mono-tech text-[10px] uppercase text-[#656565]">
                    SEED {activeDataset.seed}
                  </span>
                </div>
                <div className="rounded-lg border border-[#242424] bg-[#0B0B0B] p-2">
                  <img
                    src={api.chartUrl(activeDataset.image_filename)}
                    alt={activeDataset.title}
                    className="w-full rounded object-contain"
                  />
                </div>
              </div>

              <div className="lg:col-span-6 space-y-5">
                {/* Underlying structured dataset */}
                <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#F5F5F5]">
                    <TableIcon className="w-4 h-4 text-[#A3E635]" />
                    Underlying Structured Dataset
                  </div>
                  <div className="overflow-x-auto max-h-52">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#242424] font-mono-tech text-[10px] uppercase text-[#656565]">
                          {activeDataset.records[0] &&
                            Object.keys(activeDataset.records[0]).map((col) => (
                              <th key={col} className="py-2 pr-4">
                                {col}
                              </th>
                            ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#1A1A1A]">
                        {activeDataset.records.map((row, idx) => (
                          <tr key={idx}>
                            {Object.values(row).map((val, cIdx) => (
                              <td key={cIdx} className="py-1.5 pr-4 font-mono-tech text-[#D4D4D4]">
                                {String(val)}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* Generated questions + GT */}
                <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#F5F5F5]">
                    <Layers className="w-4 h-4 text-[#A3E635]" />
                    Generated Questions & Independent Ground Truth ({activeQuestions.length})
                  </div>
                  <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                    {activeQuestions.map((item) => (
                      <div
                        key={item.question.question_id}
                        className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-3 space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono-tech text-[10px] uppercase text-[#A0A0A0]">
                            {item.question.category.replace(/_/g, " ")}
                          </span>
                          <span className="font-mono-tech text-[11px] font-semibold text-[#A3E635]">
                            GT: {item.ground_truth.canonical_display}
                            {item.ground_truth.unit ? ` ${item.ground_truth.unit}` : ""}
                          </span>
                        </div>
                        <p className="text-xs text-[#F5F5F5]">{item.question.question_text}</p>
                        <p className="font-mono-tech text-[10px] text-[#656565]">
                          Trace: {item.ground_truth.computation_trace}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-[#262626] bg-[#0B0B0B] p-10 text-center text-xs text-[#A0A0A0]">
          No dataset batch generated yet. Configure the generator above and click Generate to
          create charts, structured datasets, and verifiable ground-truth questions.
        </div>
      )}
    </div>
  );
};
