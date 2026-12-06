import React, { useRef, useState } from "react";
import { ArrowUpRight, BookOpen } from "lucide-react";
import type { AuthUser, OverviewResponse } from "../types";
import { api } from "../api/client";
import { InteractiveChartBackdrop } from "./InteractiveChartBackdrop";
import { ThemeToggle, type ThemeMode } from "./ThemeToggle";

interface LandingHeroProps {
  overview: OverviewResponse | null;
  currentUser: AuthUser | null;
  theme: ThemeMode;
  onChangeTheme: (theme: ThemeMode) => void;
  onLaunch: (targetPage?: "overview" | "datasets" | "methodology") => void;
  onOpenLogin: () => void;
}

export const LandingHero: React.FC<LandingHeroProps> = ({
  overview,
  currentUser,
  theme,
  onChangeTheme,
  onLaunch,
  onOpenLogin,
}) => {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const cardRef = useRef<HTMLDivElement | null>(null);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, gx: 50, gy: 35, hovering: false });
  const [bgMouse, setBgMouse] = useState({ x: 0, y: 0, active: false });

  const handleStageMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const stage = stageRef.current;
    if (!stage) return;
    const rect = stage.getBoundingClientRect();
    setBgMouse({
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
      active: true,
    });
  };

  const handleStageMouseLeave = () => {
    setBgMouse((prev) => ({ ...prev, active: false }));
  };

  const handleCardMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    const ry = (px - 0.5) * 14;
    const rx = (0.5 - py) * 12;
    setTilt({
      rx,
      ry,
      gx: Math.round(px * 100),
      gy: Math.round(py * 100),
      hovering: true,
    });
  };

  const handleCardMouseLeave = () => {
    setTilt({ rx: 0, ry: 0, gx: 50, gy: 35, hovering: false });
  };

  const sampleChart = overview?.sample_chart ?? null;

  return (
    <div className="relative min-h-screen w-full bg-[#050505] p-3 sm:p-4 flex flex-col justify-between overflow-hidden">
      {/* Subtle outer frame matching reference + interactive hover graph/math canvas */}
      <div
        ref={stageRef}
        onMouseMove={handleStageMouseMove}
        onMouseLeave={handleStageMouseLeave}
        className="relative flex-1 rounded-2xl border border-[#161616] bg-[#070707] flex flex-col items-center justify-between px-4 py-4 sm:py-5 overflow-hidden"
      >
        {/* Interactive graphs, charts & math pop-up backdrop on mouse hover */}
        <InteractiveChartBackdrop mousePos={bgMouse} theme={theme} />

        {/* Top subtle bar */}
        <div className="relative z-20 w-full max-w-6xl flex flex-wrap items-center justify-between gap-3 text-[11px] uppercase tracking-[0.18em] text-[#656565]">
          <span className="font-mono-tech">VISIOBENCH // V1.0</span>
          <div className="flex flex-wrap items-center gap-3 sm:gap-4">
            <ThemeToggle theme={theme} onChangeTheme={onChangeTheme} />
            <button
              onClick={() => onLaunch("methodology")}
              className="hover:text-[#F5F5F5] transition-colors cursor-pointer"
            >
              METHODOLOGY
            </button>
            <button
              onClick={onOpenLogin}
              className="hover:text-[#F5F5F5] transition-colors cursor-pointer"
            >
              {currentUser ? currentUser.name.toUpperCase() : "SIGN IN"}
            </button>
            <button
              onClick={() => onLaunch("overview")}
              className="text-[#F5F5F5] hover:text-[#A3E635] transition-colors cursor-pointer flex items-center gap-1"
            >
              WORKBENCH <ArrowUpRight className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* Giant low-opacity background wordmark */}
        <div
          aria-hidden="true"
          className="pointer-events-none select-none absolute inset-0 flex items-center justify-center overflow-hidden z-0"
        >
          <span className="font-display font-bold uppercase tracking-[-0.045em] text-[14.2vw] leading-none text-white/[0.045] whitespace-nowrap">
            VISIOBENCH
          </span>
        </div>

        {/* Central floating 3D-tilting editorial specimen card */}
        <div
          className="relative z-10 w-full max-w-[450px] my-2"
          style={{ perspective: "1200px" }}
          onMouseMove={handleCardMouseMove}
          onMouseLeave={handleCardMouseLeave}
        >
          <div
            ref={cardRef}
            className={`relative rounded-[14px] border border-white/[0.11] p-5 sm:p-6 shadow-[0_32px_90px_rgba(0,0,0,0.85)] transition-transform duration-200 ease-out ${
              tilt.hovering ? "" : "animate-float-slow"
            }`}
            style={{
              transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg) scale(${tilt.hovering ? 1.012 : 1})`,
              transformStyle: "preserve-3d",
              background: "var(--vb-specimen-gradient)",
            }}
          >
            {/* Cursor specular light reflection & curved-page sheen */}
            <div
              className="pointer-events-none absolute inset-0 rounded-[14px] transition-opacity duration-300"
              style={{
                background: `radial-gradient(circle at ${tilt.gx}% ${tilt.gy}%, rgba(255,255,255,0.14) 0%, rgba(255,255,255,0.03) 34%, transparent 65%)`,
                opacity: tilt.hovering ? 1 : 0.45,
              }}
            />
            <div
              className="pointer-events-none absolute inset-0 rounded-[14px]"
              style={{
                background:
                  "linear-gradient(95deg, rgba(255,255,255,0.05) 0%, transparent 18%, transparent 74%, rgba(0,0,0,0.35) 91%, rgba(255,255,255,0.07) 100%)",
              }}
            />

            <div className="relative z-10 flex flex-col gap-3.5">
              {/* Editorial display headline */}
              <div className="space-y-0.5">
                <p className="font-display text-lg sm:text-xl font-normal tracking-tight text-[#A0A0A0]">
                  Automated Visual Benchmark
                </p>
                <p className="font-display text-base sm:text-lg font-normal tracking-tight text-[#8A8A8A]">
                  Dec 06, 2026
                </p>
                <h1 className="font-display text-2xl sm:text-[26px] font-bold tracking-tight text-[#F5F5F5] leading-[1.12] pt-0.5">
                  Visual Intelligence,
                  <br />
                  Measured<span className="text-[#A3E635]">.</span>
                </h1>
              </div>

              {/* Compact metadata list */}
              <div className="text-[11px] leading-snug text-[#A0A0A0] space-y-0.5 font-mono-tech">
                <p>By VISIOBENCH Pipeline</p>
                <p>Charts: Bar · Line · Grouped · Pie · Scatter</p>
                <p>Ground Truth: Deterministic NumPy / Pandas</p>
              </div>

              {/* Grayscale chart specimen frame */}
              <div className="rounded-lg border border-white/[0.08] bg-[#0B0B0B]/85 p-2.5">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#656565]">
                    {sampleChart ? `SPECIMEN // ${sampleChart.chart_id}` : "SPECIMEN PREVIEW // CHART QA"}
                  </span>
                  <span className="font-mono-tech text-[9px] uppercase tracking-[0.14em] text-[#A0A0A0]">
                    {sampleChart ? sampleChart.chart_type.toUpperCase() : "SYNTHETIC"}
                  </span>
                </div>
                {sampleChart && sampleChart.image_filename ? (
                  <div className="overflow-hidden rounded border border-[#1E1E1E] bg-[#0A0A0A]">
                    <img
                      src={api.chartUrl(sampleChart.image_filename)}
                      alt={sampleChart.title}
                      className="w-full h-22 sm:h-24 object-contain grayscale contrast-125 opacity-90"
                    />
                  </div>
                ) : (
                  <svg
                    viewBox="0 0 320 96"
                    className="w-full h-20 text-[#F5F5F5]"
                    aria-label="Monochrome chart specimen"
                  >
                    <line x1="20" y1="80" x2="305" y2="80" stroke="#2A2A2A" strokeWidth="1" />
                    <line x1="20" y1="20" x2="305" y2="20" stroke="#1A1A1A" strokeDasharray="3 3" strokeWidth="1" />
                    <line x1="20" y1="50" x2="305" y2="50" stroke="#1A1A1A" strokeDasharray="3 3" strokeWidth="1" />
                    {[
                      { x: 35, h: 32, label: "Q1" },
                      { x: 85, h: 48, label: "Q2" },
                      { x: 135, h: 41, label: "Q3" },
                      { x: 185, h: 62, label: "Q4", accent: true },
                      { x: 235, h: 52, label: "Q5" },
                    ].map((b) => (
                      <g key={b.label}>
                        <rect
                          x={b.x}
                          y={80 - b.h}
                          width="28"
                          height={b.h}
                          rx="2"
                          fill={b.accent ? "#A3E635" : "#404040"}
                        />
                        <text
                          x={b.x + 14}
                          y="92"
                          textAnchor="middle"
                          fill="#656565"
                          fontSize="8"
                          fontFamily="JetBrains Mono, monospace"
                        >
                          {b.label}
                        </text>
                      </g>
                    ))}
                  </svg>
                )}
              </div>

              {/* Concise description + CTA row */}
              <div className="flex flex-col gap-3 pt-0.5">
                <p className="text-xs leading-relaxed text-[#A0A0A0]">
                  Reproducible synthetic chart generation, independent ground-truth verification,
                  multimodal Gemini &amp; Groq evaluation, and automated failure-mode diagnostics.
                </p>

                <div className="flex flex-wrap items-center gap-3">
                  <button
                    onClick={() => onLaunch("overview")}
                    className="inline-flex items-center gap-2 rounded-md bg-[#F5F5F5] px-4 py-2 text-xs font-semibold tracking-wide text-[#050505] hover:bg-[#A3E635] transition-colors cursor-pointer"
                  >
                    Launch Benchmark
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => onLaunch("datasets")}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#2A2A2A] bg-[#111111]/80 px-3.5 py-2 text-xs font-medium text-[#D4D4D4] hover:border-[#404040] hover:text-[#F5F5F5] transition-colors cursor-pointer"
                  >
                    <BookOpen className="w-3.5 h-3.5 text-[#A0A0A0]" />
                    Generate Dataset
                  </button>
                </div>
              </div>

              {/* Card bottom edition stamp */}
              <div className="flex items-center justify-between pt-2 border-t border-white/[0.06] text-[10px] font-mono-tech text-[#656565]">
                <span>VISIOBENCH · EDITION 01</span>
                <span>EVALUATION ENGINE</span>
              </div>
            </div>
          </div>
        </div>

        {/* Bottom credits */}
        <footer className="relative z-20 text-center space-y-0.5 text-[11px] leading-snug text-[#A0A0A0]">
          <p>Made with ❤️</p>
          <p className="text-[#656565] text-[10px] uppercase tracking-[0.18em]">By</p>
          <p className="font-mono-tech text-[11px] tracking-[0.08em] text-[#D4D4D4]">
            Abdeali, Farhan, Neelavo, Shaurya
          </p>
        </footer>
      </div>
    </div>
  );
};
