import React from "react";

export const MethodologyPage: React.FC = () => {
  const sections = [
    {
      num: "01",
      title: "Why Visual Chart Reasoning Matters",
      body: "Multimodal AI models are increasingly deployed to interpret financial dashboards, scientific plots, and operational telemetry. Unlike plain-text QA, chart comprehension requires simultaneous visual perception (reading bar heights, line trajectories, legends, and pie slices), coordinate grounding, and quantitative reasoning. Small perception errors compound into incorrect business or scientific conclusions.",
    },
    {
      num: "02",
      title: "Reproducible Dataset & Chart Generation",
      body: "VISIOBENCH synthesizes structured datasets using NumPy and Pandas under deterministic per-chart seeds across five chart families (Bar, Line, Grouped Bar, Pie, and Scatter) and three complexity tiers (Low, Medium, High). Each dataset is rendered via Matplotlib at 160 DPI with clean typography, collision-free label rotation, and explicit metadata bindings.",
    },
    {
      num: "03",
      title: "Structured Question Synthesis",
      body: "For each chart, the question engine generates verifiable prompts across five core reasoning categories: Maximum/Minimum, Value Extraction, Comparison, Aggregation, and Trend Interpretation. Uniqueness guards ensure extrema and step-increase questions have no ambiguous ties, and questions incompatible with a chart modality are never emitted.",
    },
    {
      num: "04",
      title: "Independent Ground-Truth Calculation",
      body: "Ground truth is computed deterministically in Python (Pandas/NumPy) directly from the original structured dataset and the question's machine-readable specification—never by querying an AI model. Every expected answer stores an explicit computation trace and relevant input values for auditability.",
    },
    {
      num: "05",
      title: "Multimodal Evaluation Protocol",
      body: "During evaluation via Google Gemini (Gen AI SDK) and Groq Vision models, only the rendered chart PNG image and question text are passed to each vision model. The underlying dataset is strictly withheld. Each call measures wall-clock latency and preserves the complete raw response alongside the extracted final answer.",
    },
    {
      num: "06",
      title: "Normalization, Accuracy & Error Separation",
      body: "Numerical answers strip formatting commas and unit symbols while enforcing tight absolute/relative tolerances (0.25–0.6 units or 1.5–2%). Text/label checks normalize whitespace and case while rejecting ambiguous multi-label answers. Crucially, API errors and empty responses are separated from reasoning accuracy: Accuracy = Correct / (Correct + Incorrect).",
    },
    {
      num: "07",
      title: "Known Limitations",
      body: "Synthetic charts cover structured quantitative plots rather than arbitrary infographics or noisy scanned documents. Single-turn prompting measures zero-shot perception rather than multi-step tool-use with code execution. Because chart aesthetics are cleanly rendered, results represent an upper bound relative to degraded real-world screenshots.",
    },
  ];

  return (
    <div className="space-y-8 animate-fade-in max-w-4xl">
      <div className="border-b border-[#1E1E1E] pb-6 space-y-2">
        <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#656565]">
          DOCUMENTATION // BENCHMARK SPECIFICATION
        </span>
        <h1 className="font-display text-3xl font-bold tracking-tight text-[#F5F5F5]">
          Methodology & Design Rigor
        </h1>
        <p className="text-sm text-[#A0A0A0]">
          Track 2 — Visual Problem & Model Evaluation. Technical specification of how VISIOBENCH
          maintains ground-truth independence, reproducibility, and diagnostic accuracy.
        </p>
      </div>

      <div className="space-y-4">
        {sections.map((s) => (
          <section
            key={s.num}
            className="rounded-xl border border-[#222222] bg-[#111111] p-6 space-y-2"
          >
            <div className="flex items-center gap-3">
              <span className="font-mono-tech text-xs font-semibold text-[#A3E635]">{s.num}</span>
              <h2 className="font-display text-lg font-semibold text-[#F5F5F5]">{s.title}</h2>
            </div>
            <p className="text-sm leading-relaxed text-[#A0A0A0]">{s.body}</p>
          </section>
        ))}
      </div>
    </div>
  );
};
