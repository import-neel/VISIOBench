import React from "react";
import { Moon, Sun } from "lucide-react";

export type ThemeMode = "dark" | "light";

interface ThemeToggleProps {
  theme: ThemeMode;
  onChangeTheme: (theme: ThemeMode) => void;
}

export const ThemeToggle: React.FC<ThemeToggleProps> = ({ theme, onChangeTheme }) => {
  return (
    <div
      className="vb-theme-toggle inline-flex items-center rounded-md border border-[#262626] bg-[#0B0B0B] p-0.5 text-[10px] font-mono-tech uppercase tracking-wider"
      role="group"
      aria-label="Theme selector"
    >
      <button
        type="button"
        onClick={() => onChangeTheme("dark")}
        aria-pressed={theme === "dark"}
        className={`inline-flex items-center gap-1 rounded px-2 py-1 transition-colors cursor-pointer ${
          theme === "dark"
            ? "vb-toggle-active bg-[#1E1E1E] text-[#F5F5F5]"
            : "text-[#656565] hover:text-[#A0A0A0]"
        }`}
      >
        <Moon className="w-3 h-3" />
        Dark
      </button>
      <button
        type="button"
        onClick={() => onChangeTheme("light")}
        aria-pressed={theme === "light"}
        className={`inline-flex items-center gap-1 rounded px-2 py-1 transition-colors cursor-pointer ${
          theme === "light"
            ? "vb-toggle-active bg-[#1E1E1E] text-[#F5F5F5]"
            : "text-[#656565] hover:text-[#A0A0A0]"
        }`}
      >
        <Sun className="w-3 h-3" />
        Light
      </button>
    </div>
  );
};
