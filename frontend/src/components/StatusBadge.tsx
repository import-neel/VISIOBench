import React from "react";

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = status.toLowerCase();
  if (s === "correct" || s === "completed") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-[#A3E635]/30 bg-[#A3E635]/10 px-2 py-0.5 font-mono-tech text-[10px] uppercase tracking-wider text-[#A3E635]">
        <span className="h-1.5 w-1.5 rounded-full bg-[#A3E635]" />
        {status}
      </span>
    );
  }
  if (s === "incorrect" || s === "failed") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-red-500/30 bg-red-500/10 px-2 py-0.5 font-mono-tech text-[10px] uppercase tracking-wider text-red-400">
        <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
        {status}
      </span>
    );
  }
  if (s === "api_error" || s === "completed_with_errors" || s === "missing_response") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono-tech text-[10px] uppercase tracking-wider text-amber-300">
        <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
        {status.replace(/_/g, " ")}
      </span>
    );
  }
  if (s === "running") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-white/20 bg-white/10 px-2 py-0.5 font-mono-tech text-[10px] uppercase tracking-wider text-[#F5F5F5]">
        <span className="h-1.5 w-1.5 rounded-full bg-[#A3E635] animate-pulse" />
        running
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded border border-[#262626] bg-[#171717] px-2 py-0.5 font-mono-tech text-[10px] uppercase tracking-wider text-[#A0A0A0]">
      {status.replace(/_/g, " ")}
    </span>
  );
};
