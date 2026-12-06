import React, { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { LandingHero } from "./components/LandingHero";
import { SidebarNav, type PageId } from "./components/SidebarNav";
import { DatasetExplorerPage } from "./pages/DatasetExplorerPage";
import { DatasetGenerationPage } from "./pages/DatasetGenerationPage";
import { FailureAnalysisPage } from "./pages/FailureAnalysisPage";
import { MethodologyPage } from "./pages/MethodologyPage";
import { ModelEvaluationPage } from "./pages/ModelEvaluationPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ResultsPage } from "./pages/ResultsPage";
import type {
  BatchSummary,
  BenchmarkRun,
  DatasetBatch,
  HealthResponse,
  OverviewResponse,
  RunSummary,
} from "./types";

export function App() {
  const [showCover, setShowCover] = useState(true);
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [batches, setBatches] = useState<BatchSummary[]>([]);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [latestBatch, setLatestBatch] = useState<DatasetBatch | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generatingQuick, setGeneratingQuick] = useState(false);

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
      if (bList.length > 0 && !latestBatch) {
        const full = await api.getBatch(bList[0].batch_id);
        setLatestBatch(full);
      }
    } catch (err) {
      console.error("Failed to fetch VISIOBENCH state:", err);
    } finally {
      setLoading(false);
    }
  }, [latestBatch]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const handleLaunchFromCover = (target?: "overview" | "datasets" | "methodology") => {
    setActivePage(target || "overview");
    setShowCover(false);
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

  const handleBatchCreated = async (batch: DatasetBatch) => {
    setLatestBatch(batch);
    await refreshAll();
  };

  const handleRunCompleted = async (run: BenchmarkRun) => {
    setSelectedRunId(run.run_id);
    await refreshAll();
  };

  if (showCover) {
    return <LandingHero overview={overview} onLaunch={handleLaunchFromCover} />;
  }

  return (
    <div className="min-h-screen bg-[#050505] text-[#F5F5F5] flex flex-col lg:flex-row">
      <SidebarNav
        activePage={activePage}
        onSelectPage={setActivePage}
        onBackToCover={() => setShowCover(true)}
        apiKeyConfigured={health?.api_key_configured ?? false}
        defaultModel={health?.default_model ?? "gemini-3.5-flash-lite"}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
      />

      <main className="flex-1 min-w-0 px-4 sm:px-8 lg:px-10 py-8 max-w-7xl mx-auto w-full">
        {activePage === "overview" && (
          <OverviewPage
            overview={overview}
            loading={loading}
            onNavigate={setActivePage}
            onQuickGenerate={handleQuickGenerate}
            generatingQuick={generatingQuick}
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
  );
}

export default App;
