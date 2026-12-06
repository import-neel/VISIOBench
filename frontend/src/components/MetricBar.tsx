import React from "react";

interface MetricBarProps {
  label: string;
  value: number | null;
  subtitle?: string;
  highlight?: boolean;
}

export const MetricBar: React.FC<MetricBarProps> = ({ label, value, subtitle, highlight }) => {
  const pct = value !== null ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-xs font-medium text-[#E5E5E5] capitalize">
          {label.replace(/_/g, " ")}
        </span>
        <div className="flex items-center gap-3">
          {subtitle && (
            <span className="font-mono-tech text-[11px] text-[#656565]">{subtitle}</span>
          )}
          <span className="font-mono-tech text-xs font-semibold text-[#F5F5F5] w-14 text-right">
            {value !== null ? `${value.toFixed(1)}%` : "N/A"}
          </span>
        </div>
      </div>
      <div className="h-2 w-full rounded-full bg-[#1C1C1C] overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${
            highlight ? "bg-[#A3E635]" : "bg-[#E5E5E5]"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
};
