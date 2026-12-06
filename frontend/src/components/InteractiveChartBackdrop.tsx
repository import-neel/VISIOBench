import React, { useEffect, useRef } from "react";

interface SpawnedElement {
  x: number;
  y: number;
  vx: number;
  vy: number;
  kind: "bar" | "line" | "scatter" | "pie" | "bell" | "math";
  bornAt: number;
  ttl: number;
  maxAlpha: number;
  scale: number;
  accent: boolean;
  seedVals: number[];
  formula: string;
}

const MATH_FORMULAS = [
  "μ = (1/n) Σ xᵢ",
  "Δy / Δx",
  "argmax f(x)",
  "y = β₀ + β₁x + ε",
  "ρ(X,Y) = cov / σₓσᵧ",
  "Acc = TP / (TP + FP)",
  "σ² = Σ(xᵢ - μ)² / n",
  "∫ f(x) dx",
  "max(S) − min(S)",
  "P(A|B) = P(B|A)P(A)/P(B)",
  "|ŷ − y| ≤ τ",
  "R² = 1 − SSᵣₑₛ / SSₜₒₜ",
];

interface InteractiveChartBackdropProps {
  mousePos: { x: number; y: number; active: boolean };
  theme?: "dark" | "light";
}

export const InteractiveChartBackdrop: React.FC<InteractiveChartBackdropProps> = ({
  mousePos,
  theme = "dark",
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const mouseRef = useRef(mousePos);
  const themeRef = useRef(theme);
  mouseRef.current = mousePos;
  themeRef.current = theme;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let animId = 0;
    const items: SpawnedElement[] = [];
    let lastSpawnX = -999;
    let lastSpawnY = -999;
    let lastSpawnTime = 0;

    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      const w = parent.clientWidth;
      const h = parent.clientHeight;
      if (w <= 0 || h <= 0) return;
      const baseDpr = Math.min(window.devicePixelRatio || 1, 2);
      const safeDpr = h * baseDpr > 8192 ? Math.max(1, 8192 / h) : baseDpr;
      canvas.width = Math.floor(w * safeDpr);
      canvas.height = Math.floor(h * safeDpr);
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(safeDpr, 0, 0, safeDpr, 0, 0);
    };

    resize();
    window.addEventListener("resize", resize);
    const parentEl = canvas.parentElement;
    const ro =
      typeof ResizeObserver !== "undefined" && parentEl
        ? new ResizeObserver(() => resize())
        : null;
    if (ro && parentEl) {
      ro.observe(parentEl);
    }

    const spawnAt = (x: number, y: number, now: number) => {
      const kinds: SpawnedElement["kind"][] = [
        "bar",
        "line",
        "scatter",
        "pie",
        "bell",
        "math",
        "math",
      ];
      const kind = kinds[Math.floor(Math.random() * kinds.length)];
      const jitterAngle = Math.random() * Math.PI * 2;
      const jitterRadius = 18 + Math.random() * 58;
      const sx = x + Math.cos(jitterAngle) * jitterRadius;
      const sy = y + Math.sin(jitterAngle) * jitterRadius;

      items.push({
        x: sx,
        y: sy,
        vx: (Math.random() - 0.5) * 0.25,
        vy: -0.22 - Math.random() * 0.28,
        kind,
        bornAt: now,
        ttl: 1350 + Math.random() * 750,
        maxAlpha: 0.2 + Math.random() * 0.22,
        scale: 0.85 + Math.random() * 0.35,
        accent: Math.random() < 0.28,
        seedVals: Array.from({ length: 6 }, () => 0.2 + Math.random() * 0.78),
        formula: MATH_FORMULAS[Math.floor(Math.random() * MATH_FORMULAS.length)],
      });
      if (items.length > 36) {
        items.shift();
      }
    };

    const drawMiniGraph = (item: SpawnedElement, alpha: number) => {
      const isLight = themeRef.current === "light";
      ctx.save();
      ctx.translate(item.x, item.y);
      ctx.scale(item.scale, item.scale);
      const strokeMain = isLight
        ? `rgba(24, 24, 27, ${alpha * 1.1})`
        : `rgba(235, 235, 235, ${alpha})`;
      const strokeMuted = isLight
        ? `rgba(82, 82, 91, ${alpha * 0.75})`
        : `rgba(140, 140, 140, ${alpha * 0.65})`;
      const accentColor = item.accent
        ? isLight
          ? `rgba(77, 124, 15, ${Math.min(0.75, alpha * 1.5)})`
          : `rgba(163, 230, 53, ${Math.min(0.6, alpha * 1.35)})`
        : isLight
        ? `rgba(39, 39, 42, ${alpha})`
        : `rgba(212, 212, 216, ${alpha * 0.9})`;

      if (item.kind === "math") {
        ctx.font = '500 12px "JetBrains Mono", monospace';
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillStyle = item.accent ? accentColor : strokeMain;
        ctx.fillText(item.formula, 0, 0);
        ctx.restore();
        return;
      }

      if (item.kind === "bar") {
        const w = 64;
        const h = 42;
        ctx.strokeStyle = strokeMuted;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(-w / 2, h / 2);
        ctx.lineTo(w / 2, h / 2);
        ctx.moveTo(-w / 2, -h / 2);
        ctx.lineTo(-w / 2, h / 2);
        ctx.stroke();

        const bars = 5;
        const bw = 7;
        const gap = 4;
        const maxIdx = item.seedVals.slice(0, bars).reduce((bi, v, i, arr) => (v > arr[bi] ? i : bi), 0);
        for (let i = 0; i < bars; i++) {
          const bh = item.seedVals[i] * (h - 6);
          const bx = -w / 2 + 6 + i * (bw + gap);
          const by = h / 2 - bh;
          ctx.fillStyle = i === maxIdx ? accentColor : strokeMain;
          ctx.fillRect(bx, by, bw, bh);
        }
      } else if (item.kind === "line") {
        const w = 72;
        const h = 38;
        ctx.strokeStyle = strokeMuted;
        ctx.lineWidth = 0.8;
        ctx.strokeRect(-w / 2, -h / 2, w, h);

        ctx.strokeStyle = strokeMain;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        const n = item.seedVals.length;
        for (let i = 0; i < n; i++) {
          const px = -w / 2 + 6 + (i / (n - 1)) * (w - 12);
          const py = h / 2 - 5 - item.seedVals[i] * (h - 10);
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.stroke();

        for (let i = 0; i < n; i++) {
          const px = -w / 2 + 6 + (i / (n - 1)) * (w - 12);
          const py = h / 2 - 5 - item.seedVals[i] * (h - 10);
          ctx.fillStyle = i === n - 1 ? accentColor : strokeMain;
          ctx.beginPath();
          ctx.arc(px, py, 2, 0, Math.PI * 2);
          ctx.fill();
        }
      } else if (item.kind === "scatter") {
        const w = 64;
        const h = 44;
        ctx.strokeStyle = strokeMuted;
        ctx.lineWidth = 0.9;
        ctx.beginPath();
        ctx.moveTo(-w / 2, h / 2);
        ctx.lineTo(w / 2, h / 2);
        ctx.moveTo(-w / 2, -h / 2);
        ctx.lineTo(-w / 2, h / 2);
        ctx.stroke();

        // Trend line
        ctx.strokeStyle = isLight
          ? `rgba(77, 124, 15, ${Math.min(0.75, alpha * 1.4)})`
          : `rgba(163, 230, 53, ${alpha * 0.65})`;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(-w / 2 + 6, h / 2 - 8);
        ctx.lineTo(w / 2 - 6, -h / 2 + 8);
        ctx.stroke();
        ctx.setLineDash([]);

        for (let i = 0; i < 6; i++) {
          const px = -w / 2 + 8 + ((i + item.seedVals[(i + 1) % 6] * 0.5) / 6) * (w - 14);
          const py = h / 2 - 6 - item.seedVals[i] * (h - 12);
          ctx.fillStyle = i % 2 === 0 ? strokeMain : accentColor;
          ctx.beginPath();
          ctx.arc(px, py, 2.2, 0, Math.PI * 2);
          ctx.fill();
        }
      } else if (item.kind === "pie") {
        const r = 18;
        let start = -Math.PI / 2;
        const slices = item.seedVals.slice(0, 4);
        const total = slices.reduce((a, b) => a + b, 0);
        slices.forEach((v, idx) => {
          const angle = (v / total) * Math.PI * 2;
          ctx.beginPath();
          ctx.moveTo(0, 0);
          ctx.arc(0, 0, r, start, start + angle);
          ctx.closePath();
          ctx.strokeStyle = strokeMain;
          ctx.lineWidth = 1.1;
          ctx.fillStyle =
            idx === 0
              ? isLight
                ? `rgba(77, 124, 15, ${alpha * 0.35})`
                : `rgba(163, 230, 53, ${alpha * 0.35})`
              : isLight
              ? `rgba(24, 24, 27, ${alpha * (0.08 + idx * 0.05)})`
              : `rgba(255, 255, 255, ${alpha * (0.08 + idx * 0.06)})`;
          ctx.fill();
          ctx.stroke();
          start += angle;
        });
      } else if (item.kind === "bell") {
        const w = 74;
        const h = 36;
        ctx.strokeStyle = strokeMuted;
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(-w / 2, h / 2);
        ctx.lineTo(w / 2, h / 2);
        ctx.stroke();

        ctx.strokeStyle = accentColor;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        for (let t = -3; t <= 3.05; t += 0.25) {
          const px = (t / 3) * (w / 2 - 4);
          const gauss = Math.exp(-0.5 * t * t);
          const py = h / 2 - gauss * (h - 6);
          if (t === -3) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.stroke();
      }

      ctx.restore();
    };

    const render = (now: number) => {
      const parent = canvas.parentElement;
      const w = parent ? parent.clientWidth : canvas.width;
      const h = parent ? parent.clientHeight : canvas.height;
      ctx.clearRect(0, 0, w, h);

      const m = mouseRef.current;

      // Subtle cursor radial illumination grid dots on background
      if (m.active) {
        const isLight = themeRef.current === "light";
        const grad = ctx.createRadialGradient(m.x, m.y, 10, m.x, m.y, 260);
        grad.addColorStop(
          0,
          isLight ? "rgba(77, 124, 15, 0.08)" : "rgba(163, 230, 53, 0.06)"
        );
        grad.addColorStop(
          0.45,
          isLight ? "rgba(17, 17, 17, 0.035)" : "rgba(255, 255, 255, 0.03)"
        );
        grad.addColorStop(1, "rgba(0, 0, 0, 0)");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, w, h);

        // Subtle local coordinate grid ticks near cursor
        const step = 36;
        const startX = Math.max(0, Math.floor((m.x - 200) / step) * step);
        const endX = Math.min(w, m.x + 200);
        const startY = Math.max(0, Math.floor((m.y - 200) / step) * step);
        const endY = Math.min(h, m.y + 200);
        for (let gx = startX; gx <= endX; gx += step) {
          for (let gy = startY; gy <= endY; gy += step) {
            const dist = Math.hypot(gx - m.x, gy - m.y);
            if (dist < 200) {
              const dotAlpha = (1 - dist / 200) * 0.22;
              ctx.fillStyle = isLight
                ? `rgba(24, 24, 27, ${dotAlpha})`
                : `rgba(220, 220, 220, ${dotAlpha})`;
              ctx.fillRect(gx - 0.75, gy - 0.75, 1.5, 1.5);
            }
          }
        }

        if (!prefersReduced) {
          const movedDist = Math.hypot(m.x - lastSpawnX, m.y - lastSpawnY);
          if (movedDist > 28 && now - lastSpawnTime > 65) {
            spawnAt(m.x, m.y, now);
            lastSpawnX = m.x;
            lastSpawnY = m.y;
            lastSpawnTime = now;
          }
        }
      }

      // Update & draw spawned charts/math specimens
      for (let i = items.length - 1; i >= 0; i--) {
        const it = items[i];
        const age = now - it.bornAt;
        if (age >= it.ttl) {
          items.splice(i, 1);
          continue;
        }
        const progress = age / it.ttl;
        // Smooth pop-in (first 18%) and gradual fade-out
        const envelope =
          progress < 0.18
            ? progress / 0.18
            : Math.max(0, 1 - (progress - 0.18) / 0.82);
        it.x += it.vx;
        it.y += it.vy;
        drawMiniGraph(it, it.maxAlpha * envelope);
      }

      animId = window.requestAnimationFrame(render);
    };

    animId = window.requestAnimationFrame(render);
    return () => {
      window.cancelAnimationFrame(animId);
      window.removeEventListener("resize", resize);
      if (ro) ro.disconnect();
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 z-[1]"
    />
  );
};
