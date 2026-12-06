import React from "react";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  BookOpen,
  Database,
  Layers,
  LogIn,
  LogOut,
  Menu,
  Play,
  X,
} from "lucide-react";
import type { AuthUser } from "../types";
import { ThemeToggle, type ThemeMode } from "./ThemeToggle";

export type PageId =
  | "overview"
  | "datasets"
  | "evaluate"
  | "results"
  | "failures"
  | "explorer"
  | "methodology";

interface SidebarNavProps {
  activePage: PageId;
  onSelectPage: (page: PageId) => void;
  onBackToCover: () => void;
  apiKeyConfigured: boolean;
  openaiKeyConfigured?: boolean;
  defaultModel: string;
  currentUser: AuthUser | null;
  isGuest: boolean;
  onSignOut: () => void;
  onOpenLogin: () => void;
  theme: ThemeMode;
  onChangeTheme: (theme: ThemeMode) => void;
  mobileOpen: boolean;
  setMobileOpen: (open: boolean) => void;
}

const NAV_ITEMS: { id: PageId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "overview", label: "Overview", icon: Activity },
  { id: "datasets", label: "Dataset Generation", icon: Layers },
  { id: "evaluate", label: "Model Evaluation", icon: Play },
  { id: "results", label: "Results", icon: BarChart3 },
  { id: "failures", label: "Failure Analysis", icon: AlertTriangle },
  { id: "explorer", label: "Dataset Explorer", icon: Database },
  { id: "methodology", label: "Methodology", icon: BookOpen },
];

export const SidebarNav: React.FC<SidebarNavProps> = ({
  activePage,
  onSelectPage,
  onBackToCover,
  apiKeyConfigured,
  openaiKeyConfigured = false,
  defaultModel,
  currentUser,
  isGuest,
  onSignOut,
  onOpenLogin,
  theme,
  onChangeTheme,
  mobileOpen,
  setMobileOpen,
}) => {
  const navContent = (
    <div className="flex h-full flex-col justify-between bg-[#0B0B0B] border-r border-[#1F1F1F] p-5">
      <div className="space-y-7">
        {/* Brand header */}
        <div className="flex items-center justify-between">
          <div>
            <div className="font-display text-lg font-bold tracking-tight text-[#F5F5F5]">
              VISIOBENCH<span className="text-[#A3E635]">.</span>
            </div>
            <p className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#656565] mt-0.5">
              TRACK 02 · BENCHMARK
            </p>
          </div>
          <button
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded text-[#A0A0A0] hover:text-[#F5F5F5]"
            aria-label="Close navigation"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Cover return link */}
        <button
          onClick={onBackToCover}
          className="w-full flex items-center gap-2 rounded-md border border-[#1E1E1E] bg-[#111111] px-3 py-2 text-xs text-[#A0A0A0] hover:text-[#F5F5F5] hover:border-[#2E2E2E] transition-colors cursor-pointer"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Cover Specimen</span>
        </button>

        {/* Primary nav */}
        <nav className="space-y-1" aria-label="Dashboard Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  onSelectPage(item.id);
                  setMobileOpen(false);
                }}
                className={`w-full flex items-center justify-between rounded-md px-3 py-2.5 text-xs font-medium transition-colors cursor-pointer ${
                  isActive
                    ? "bg-[#171717] text-[#F5F5F5] border border-[#2A2A2A]"
                    : "text-[#A0A0A0] hover:bg-[#111111] hover:text-[#F5F5F5] border border-transparent"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={`w-4 h-4 ${isActive ? "text-[#A3E635]" : "text-[#656565]"}`}
                  />
                  {item.label}
                </span>
                {isActive && <span className="h-1.5 w-1.5 rounded-full bg-[#A3E635]" />}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom runtime readiness & account card */}
      <div className="space-y-3">
        <div className="rounded-lg border border-[#1F1F1F] bg-[#111111] p-3.5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#656565]">
              PROVIDERS
            </span>
            <span className="inline-flex items-center gap-1.5 font-mono-tech text-[10px] text-[#A0A0A0]">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  apiKeyConfigured ? "bg-[#A3E635]" : "bg-amber-400"
                }`}
              />
              GEMINI
              <span
                className={`ml-1 h-1.5 w-1.5 rounded-full ${
                  openaiKeyConfigured ? "bg-[#A3E635]" : "bg-[#656565]"
                }`}
              />
              OPENAI
            </span>
          </div>
          <div className="text-[11px] text-[#A0A0A0] truncate font-mono-tech">
            {defaultModel}
          </div>
        </div>

        <div className="rounded-lg border border-[#1F1F1F] bg-[#111111] p-3.5 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="text-xs font-medium text-[#F5F5F5] truncate">
              {currentUser ? currentUser.name : isGuest ? "Guest Researcher" : "Signed Out"}
            </div>
            <div className="font-mono-tech text-[10px] text-[#656565] truncate">
              {currentUser ? currentUser.email : "Demo / Judge Session"}
            </div>
          </div>
          {currentUser || isGuest ? (
            <button
              onClick={onSignOut}
              title={currentUser ? "Sign Out" : "Sign In / Switch Account"}
              className="shrink-0 rounded border border-[#262626] bg-[#171717] p-1.5 text-[#A0A0A0] hover:text-[#F5F5F5] hover:border-[#3A3A3A] cursor-pointer"
            >
              {currentUser ? <LogOut className="w-3.5 h-3.5" /> : <LogIn className="w-3.5 h-3.5" />}
            </button>
          ) : (
            <button
              onClick={onOpenLogin}
              title="Sign In"
              className="shrink-0 rounded border border-[#262626] bg-[#171717] p-1.5 text-[#A3E635] hover:border-[#3A3A3A] cursor-pointer"
            >
              <LogIn className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile top bar */}
      <div className="lg:hidden sticky top-0 z-30 flex items-center justify-between gap-2 border-b border-[#1F1F1F] bg-[#0B0B0B]/95 backdrop-blur px-4 py-3">
        <span className="font-display text-base font-bold text-[#F5F5F5]">
          VISIOBENCH<span className="text-[#A3E635]">.</span>
        </span>
        <div className="flex items-center gap-2">
          <ThemeToggle theme={theme} onChangeTheme={onChangeTheme} />
          <button
            onClick={() => setMobileOpen(true)}
            className="inline-flex items-center gap-1.5 rounded border border-[#262626] bg-[#111111] px-2.5 py-1.5 text-xs text-[#F5F5F5]"
            aria-label="Open menu"
          >
            <Menu className="w-4 h-4" />
            Menu
          </button>
        </div>
      </div>

      {/* Desktop fixed sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {navContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div className="w-64 h-full">{navContent}</div>
          <div
            className="flex-1 bg-black/70 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}
    </>
  );
};
