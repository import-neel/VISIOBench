import React, { useCallback, useEffect, useRef, useState } from "react";
import { api, TOKEN_STORAGE_KEY } from "./api/client";
import { AuthModal } from "./components/AuthModal";
import { InteractiveChartBackdrop } from "./components/InteractiveChartBackdrop";
import { LandingHero } from "./components/LandingHero";
import { SidebarNav, type PageId } from "./components/SidebarNav";
import { ThemeToggle, type ThemeMode } from "./components/ThemeToggle";
import { DatasetExplorerPage } from "./pages/DatasetExplorerPage";
import { DatasetGenerationPage } from "./pages/DatasetGenerationPage";
import { FailureAnalysisPage } from "./pages/FailureAnalysisPage";
import { MethodologyPage } from "./pages/MethodologyPage";
import { ModelEvaluationPage } from "./pages/ModelEvaluationPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ResultsPage } from "./pages/ResultsPage";
import type {
  AuthUser,
  BatchSummary,
  BenchmarkRun,
  DatasetBatch,
  HealthResponse,
  OverviewResponse,
  RunSummary,
} from "./types";

export function App() {
  const [view, setView] = useState<"cover" | "dashboard">("cover");
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState<"login" | "register">("login");
  const [pendingPage, setPendingPage] = useState<PageId>("overview");
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);
  const [isGuest, setIsGuest] = useState<boolean>(false);
  const [theme, setTheme] = useState<ThemeMode>(() => {
    try {
      const saved = window.localStorage.getItem("visiobench_theme");
      return saved === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  });

  useEffect(() => {
    document.documentElement.classList.toggle("theme-light", theme === "light");
    try {
      window.localStorage.setItem("visiobench_theme", theme);
    } catch {
      // Ignore storage errors
    }
  }, [theme]);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [batches, setBatches] = useState<BatchSummary[]>([]);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [latestBatch, setLatestBatch] = useState<DatasetBatch | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generatingQuick, setGeneratingQuick] = useState(false);
  const [resettingWorkspace, setResettingWorkspace] = useState(false);
  const workbenchStageRef = useRef<HTMLDivElement | null>(null);
  const [workbenchMouse, setWorkbenchMouse] = useState({ x: 0, y: 0, active: false });

  const handleWorkbenchMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const stage = workbenchStageRef.current;
    if (!stage) return;
    const rect = stage.getBoundingClientRect();
    setWorkbenchMouse({
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
      active: true,
    });
  };

  const handleWorkbenchMouseLeave = () => {
    setWorkbenchMouse((prev) => ({ ...prev, active: false }));
  };

  const refreshAll = useCallback(async () => {
    setLoading(true);
    try {
      const [h, ov, bList, rList] = await Promise.all([
        api.getHealth(),
        api.getOverview(),
        api.listBatches(),
        api.listEvaluations(),
      ]);
      setHealth(h);
      setOverview(ov);
      setBatches(bList);
      setRuns(rList);
      if (bList.length > 0) {
        const full = await api.getBatch(bList[0].batch_id);
        setLatestBatch(full);
      } else {
        setLatestBatch(null);
      }
    } catch (err) {
      console.error("Failed to fetch VISIOBENCH state:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    try {
      const savedToken = window.localStorage.getItem(TOKEN_STORAGE_KEY);
      if (savedToken) {
        api
          .getMe(savedToken)
          .then((res) => {
            setCurrentUser(res.user);
            refreshAll();
          })
          .catch(() => {
            window.localStorage.removeItem(TOKEN_STORAGE_KEY);
            refreshAll();
          });
        return;
      }
    } catch {
      // Ignore storage access errors
    }
    refreshAll();
  }, [refreshAll]);

  const clearClientWorkspaceState = () => {
    setOverview(null);
    setBatches([]);
    setRuns([]);
    setLatestBatch(null);
    setSelectedRunId(null);
  };

  const handleLaunchFromCover = (target?: "overview" | "datasets" | "methodology") => {
    const nextPage = target || "overview";
    setPendingPage(nextPage);
    if (currentUser || isGuest) {
      setActivePage(nextPage);
      setView("dashboard");
    } else {
      // Always pop Sign In / Create Account modal when trying to enter without signing in
      setAuthModalMode("login");
      setAuthModalOpen(true);
    }
  };

  const handleAuthenticated = async (token: string, user: AuthUser) => {
    try {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } catch {
      // Ignore storage errors
    }
    clearClientWorkspaceState();
    setIsGuest(false);
    setCurrentUser(user);
    setAuthModalOpen(false);
    setActivePage(pendingPage);
    setView("dashboard");
    await refreshAll();
  };

  const handleContinueAsGuest = async () => {
    try {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
    clearClientWorkspaceState();
    setCurrentUser(null);
    setIsGuest(true);
    setAuthModalOpen(false);
    setActivePage(pendingPage);
    setView("dashboard");
    await refreshAll();
  };

  const handleSignOut = async () => {
    api.logout().catch(() => {});
    try {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
    clearClientWorkspaceState();
    setCurrentUser(null);
    setIsGuest(false);
    setView("cover");
    setAuthModalMode("login");
    setAuthModalOpen(true);
    await refreshAll();
  };

  const handleQuickGenerate = async () => {
    setGeneratingQuick(true);
    try {
      const batch = await api.generateBatch({
        num_charts: 10,
        chart_types: ["bar", "line", "grouped_bar", "pie", "scatter"],
        num_points: null,
        complexity: "medium",
        seed: Math.floor(Date.now() % 100000),
        questions_per_chart: 4,
        chart_theme: "publication_light",
      });
      setLatestBatch(batch);
      await refreshAll();
      setActivePage("datasets");
    } catch (err) {
      console.error("Quick generate failed:", err);
    } finally {
      setGeneratingQuick(false);
    }
  };

  const handleResetWorkspace = async () => {
    setResettingWorkspace(true);
    try {
      await api.resetWorkspace();
      clearClientWorkspaceState();
      await refreshAll();
    } catch (err) {
      console.error("Workspace reset failed:", err);
    } finally {
      setResettingWorkspace(false);
    }
  };

  const handleBatchCreated = async (batch: DatasetBatch) => {
    setLatestBatch(batch);
    await refreshAll();
  };

  const handleRunCompleted = async (run: BenchmarkRun) => {
    setSelectedRunId(run.run_id);
    await refreshAll();
  };

  return (
    <>
      {view === "cover" ? (
        <LandingHero
          overview={overview}
          currentUser={currentUser}
          theme={theme}
          onChangeTheme={setTheme}
          onLaunch={handleLaunchFromCover}
          onOpenLogin={() => {
            setPendingPage("overview");
            setAuthModalMode("login");
            setAuthModalOpen(true);
          }}
        />
      ) : (
        <div className="min-h-screen bg-[#050505] text-[#F5F5F5] flex flex-col lg:flex-row">
          <SidebarNav
            activePage={activePage}
            onSelectPage={setActivePage}
            onBackToCover={() => setView("cover")}
            apiKeyConfigured={health?.api_key_configured ?? false}
            groqKeyConfigured={health?.groq_api_key_configured ?? false}
            defaultModel={health?.default_model ?? "gemini-3.5-flash-lite"}
            currentUser={currentUser}
            isGuest={isGuest}
            onSignOut={handleSignOut}
            onOpenLogin={() => {
              setPendingPage(activePage);
              setAuthModalMode("login");
              setAuthModalOpen(true);
            }}
            theme={theme}
            onChangeTheme={setTheme}
            mobileOpen={mobileOpen}
            setMobileOpen={setMobileOpen}
          />

          <div
            ref={workbenchStageRef}
            onMouseMove={handleWorkbenchMouseMove}
            onMouseLeave={handleWorkbenchMouseLeave}
            className="relative flex-1 min-w-0 flex flex-col bg-[#050505] overflow-clip"
          >
            {/* Interactive graphs, charts & math pop-up backdrop across every section */}
            <InteractiveChartBackdrop mousePos={workbenchMouse} theme={theme} />

            <header className="relative z-10 hidden lg:flex items-center justify-between border-b border-[#1A1A1A] bg-[#070707] px-10 py-3">
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
                VISIOBENCH // {activePage.toUpperCase()}
              </span>
              <ThemeToggle theme={theme} onChangeTheme={setTheme} />
            </header>

            <main className="relative z-10 flex-1 min-w-0 px-4 sm:px-8 lg:px-10 py-8 max-w-7xl mx-auto w-full">
            {activePage === "overview" && (
              <OverviewPage
                overview={overview}
                loading={loading}
                onNavigate={setActivePage}
                onQuickGenerate={handleQuickGenerate}
                generatingQuick={generatingQuick}
                onResetWorkspace={handleResetWorkspace}
                resettingWorkspace={resettingWorkspace}
              />
            )}
            {activePage === "datasets" && (
              <DatasetGenerationPage
                onBatchCreated={handleBatchCreated}
                latestBatch={latestBatch}
              />
            )}
            {activePage === "evaluate" && (
              <ModelEvaluationPage
                health={health}
                batches={batches}
                onRunCompleted={handleRunCompleted}
              />
            )}
            {activePage === "results" && (
              <ResultsPage runs={runs} initialRunId={selectedRunId} />
            )}
            {activePage === "failures" && <FailureAnalysisPage runs={runs} />}
            {activePage === "explorer" && <DatasetExplorerPage batches={batches} />}
            {activePage === "methodology" && <MethodologyPage />}
            </main>
          </div>
        </div>
      )}

      <AuthModal
        open={authModalOpen}
        initialMode={authModalMode}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={handleAuthenticated}
        onContinueAsGuest={handleContinueAsGuest}
      />
    </>
  );
}

export default App;
