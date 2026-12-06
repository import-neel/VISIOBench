import React, { useEffect, useState } from "react";
import { Download, Search } from "lucide-react";
import { api } from "../api/client";
import type { BatchSummary, DatasetBatch } from "../types";

interface DatasetExplorerPageProps {
  batches: BatchSummary[];
}

export const DatasetExplorerPage: React.FC<DatasetExplorerPageProps> = ({ batches }) => {
  const [selectedBatchId, setSelectedBatchId] = useState<string>(batches[0]?.batch_id || "");
  const [batchDetail, setBatchDetail] = useState<DatasetBatch | null>(null);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [selectedChartId, setSelectedChartId] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedBatchId && batches.length > 0) {
      setSelectedBatchId(batches[0].batch_id);
    }
  }, [batches, selectedBatchId]);

  useEffect(() => {
    if (!selectedBatchId) {
      setBatchDetail(null);
      return;
    }
    api
      .getBatch(selectedBatchId)
      .then((b) => {
        setBatchDetail(b);
        setSelectedChartId(b.datasets[0]?.chart_id ?? null);
      })
      .catch(() => setBatchDetail(null));
  }, [selectedBatchId]);

  if (batches.length === 0) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            INSPECTOR // CHARTS, DATA & GROUND TRUTH
          </span>
          <h1 className="font-display text-3xl font-bold text-[#F5F5F5]">Dataset Explorer</h1>
        </div>
        <div className="rounded-xl border border-dashed border-[#262626] bg-[#0B0B0B] p-12 text-center text-xs text-[#A0A0A0]">
          No generated batches yet. Generate a dataset batch first to inspect chart PNGs,
          structured tables, and ground-truth computations.
        </div>
      </div>
    );
  }

  const filteredDatasets = (batchDetail?.datasets ?? []).filter((d) => {
    const matchType = typeFilter === "all" || d.chart_type === typeFilter;
    const q = search.trim().toLowerCase();
    const matchSearch =
      !q ||
      d.chart_id.toLowerCase().includes(q) ||
      d.title.toLowerCase().includes(q) ||
      d.chart_type.toLowerCase().includes(q);
    return matchType && matchSearch;
  });

  const activeDataset =
    filteredDatasets.find((d) => d.chart_id === selectedChartId) || filteredDatasets[0] || null;

  const activeQuestions =
    batchDetail?.questions.filter((q) => q.question.chart_id === activeDataset?.chart_id) || [];

  return (
    <div className="space-y-7 animate-fade-in">
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-[#1E1E1E] pb-6">
        <div className="space-y-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
            INSPECTOR // VERIFIABLE SPECIMENS
          </span>
          <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
            Dataset Explorer
          </h1>
          <p className="text-sm text-[#A0A0A0]">
            Inspect generated chart PNGs alongside their exact structured data records, question
            prompts, and independent ground-truth derivations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={selectedBatchId}
            onChange={(e) => setSelectedBatchId(e.target.value)}
            className="rounded-md border border-[#262626] bg-[#111111] px-3 py-2 font-mono-tech text-xs text-[#F5F5F5]"
          >
            {batches.map((b) => (
              <option key={b.batch_id} value={b.batch_id}>
                {b.batch_id} ({b.num_charts} charts)
              </option>
            ))}
          </select>
          {selectedBatchId && (
            <a
              href={api.batchZipUrl(selectedBatchId)}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#262626] bg-[#111111] px-3 py-2 text-xs text-[#E5E5E5] hover:border-[#404040]"
            >
              <Download className="w-3.5 h-3.5 text-[#A3E635]" /> ZIP Bundle
            </a>
          )}
        </div>
      </div>

      {/* Filter bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-3.5 h-3.5 text-[#656565] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search chart ID or title..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-md border border-[#262626] bg-[#111111] pl-9 pr-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap gap-1.5">
          {["all", "bar", "line", "grouped_bar", "pie", "scatter"].map((t) => (
            <button
              key={t}
              onClick={() => setTypeFilter(t)}
              className={`rounded px-2.5 py-1.5 font-mono-tech text-[10px] uppercase cursor-pointer ${
                typeFilter === t
                  ? "bg-[#F5F5F5] text-[#050505]"
                  : "border border-[#262626] bg-[#111111] text-[#A0A0A0]"
              }`}
            >
              {t.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      </div>

      {/* Master-detail split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 space-y-2 max-h-[680px] overflow-y-auto pr-1">
          {filteredDatasets.map((d) => {
            const active = d.chart_id === activeDataset?.chart_id;
            return (
              <button
                key={d.chart_id}
                onClick={() => setSelectedChartId(d.chart_id)}
                className={`w-full text-left rounded-lg border p-3.5 transition-colors cursor-pointer ${
                  active
                    ? "border-[#A3E635] bg-[#171717]"
                    : "border-[#222222] bg-[#111111] hover:border-[#333333]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono-tech text-[10px] text-[#A3E635]">
                    {d.chart_type.toUpperCase()}
                  </span>
                  <span className="font-mono-tech text-[10px] text-[#656565]">
                    SEED {d.seed}
                  </span>
                </div>
                <div className="text-xs font-medium text-[#F5F5F5] mt-1">{d.title}</div>
                <div className="font-mono-tech text-[10px] text-[#656565] mt-0.5 truncate">
                  {d.chart_id}
                </div>
              </button>
            );
          })}
        </div>

        <div className="lg:col-span-8 space-y-5">
          {activeDataset ? (
            <>
              <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">
                      {activeDataset.title}
                    </h2>
                    <p className="font-mono-tech text-[11px] text-[#A0A0A0]">
                      {activeDataset.chart_id} · Complexity: {activeDataset.complexity} · Unit:{" "}
                      {activeDataset.unit || "none"}
                    </p>
                  </div>
                  <a
                    href={api.chartUrl(activeDataset.image_filename)}
                    download={activeDataset.image_filename}
                    className="inline-flex items-center gap-1.5 rounded border border-[#262626] bg-[#171717] px-3 py-1.5 text-xs text-[#E5E5E5] hover:border-[#404040]"
                  >
                    <Download className="w-3.5 h-3.5" /> PNG
                  </a>
                </div>

                <div className="rounded-lg border border-[#242424] bg-[#0B0B0B] p-3">
                  <img
                    src={api.chartUrl(activeDataset.image_filename)}
                    alt={activeDataset.title}
                    className="w-full max-h-[380px] object-contain mx-auto rounded"
                  />
                </div>
              </div>

              {/* Structured Table */}
              <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-3">
                <h3 className="font-display text-sm font-semibold text-[#F5F5F5]">
                  Original Structured Data ({activeDataset.records.length} rows)
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#242424] font-mono-tech text-[10px] uppercase text-[#656565]">
                        {activeDataset.records[0] &&
                          Object.keys(activeDataset.records[0]).map((k) => (
                            <th key={k} className="py-2 pr-4">
                              {k}
                            </th>
                          ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1A1A1A]">
                      {activeDataset.records.map((row, idx) => (
                        <tr key={idx}>
                          {Object.values(row).map((v, cIdx) => (
                            <td key={cIdx} className="py-2 pr-4 font-mono-tech text-[#D4D4D4]">
                              {String(v)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Ground Truth Questions */}
              <div className="rounded-xl border border-[#222222] bg-[#111111] p-5 space-y-3">
                <h3 className="font-display text-sm font-semibold text-[#F5F5F5]">
                  Questions & Independent Ground Truth ({activeQuestions.length})
                </h3>
                <div className="space-y-3">
                  {activeQuestions.map((item) => (
                    <div
                      key={item.question.question_id}
                      className="rounded-lg border border-[#1E1E1E] bg-[#0B0B0B] p-4 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono-tech text-[10px] uppercase text-[#A0A0A0]">
                          {item.question.question_id} · {item.question.category}
                        </span>
                        <span className="font-mono-tech text-xs font-semibold text-[#A3E635]">
                          Expected: {item.ground_truth.canonical_display}
                          {item.ground_truth.unit ? ` ${item.ground_truth.unit}` : ""}
                        </span>
                      </div>
                      <p className="text-xs text-[#F5F5F5]">{item.question.question_text}</p>
                      <p className="font-mono-tech text-[10px] text-[#656565]">
                        Computation: {item.ground_truth.computation_trace}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-[#222222] bg-[#111111] p-8 text-xs text-[#A0A0A0]">
              No charts match the active filter.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
