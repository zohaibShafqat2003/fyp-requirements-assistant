// apps/ui/src/app/run/[id]/BlueprintClient.tsx
"use client";

import { useState, useCallback, useEffect } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { AlertCircle, RefreshCw } from "lucide-react";
import { useBlueprintData } from "@/hooks/useBlueprintData";
import { BlueprintSkeleton } from "@/components/blueprint/BlueprintSkeleton";
import { BlueprintSidebar } from "@/components/blueprint/BlueprintSidebar";
import { TraceabilityPanel } from "@/components/blueprint/TraceabilityPanel";
import { ViewModeToggle } from "@/components/blueprint/ViewModeToggle";
import { DocumentView } from "@/components/blueprint/DocumentView";
import { StoryBoardView } from "@/components/blueprint/StoryBoardView";
import { HeatmapView } from "@/components/blueprint/HeatmapView";
import { PipelineView } from "@/components/pipeline/PipelineView";
import { Omnibar } from "@/components/blueprint/Omnibar";
import { MasterDrawer } from "@/components/blueprint/MasterDrawer";
import { OverviewDashboard } from "@/components/blueprint/OverviewDashboard";
import { StoryMasterDetail } from "@/components/blueprint/StoryMasterDetail";
import { UIUXPanel } from "@/components/blueprint/UIUXPanel";
import { TechnicalPanel } from "@/components/blueprint/TechnicalPanel";
import { QualitySection } from "@/components/blueprint/QualitySection";
import { ArtifactGrid } from "@/components/blueprint/ArtifactGrid";
import { PrototypePanel } from "@/components/blueprint/PrototypePanel";
import { useStitchPolling } from "@/hooks/useStitchPolling";
import { useStitchStore } from "@/stores/useStitchStore";
import { Button } from "@/components/ui/button";
import type { ViewMode, ModuleId } from "@/types/blueprint";
import { AnimatePresence, motion } from "framer-motion";

const VIEW_MODES: ViewMode[] = ["blueprint", "traceability", "document", "board", "heatmap", "pipeline"];

function isViewMode(v: string | null): v is ViewMode {
  return VIEW_MODES.includes(v as ViewMode);
}

type Props = {
  runId: string;
  apiBase: string;
};

export function BlueprintClient({ runId, apiBase }: Props) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawView = searchParams.get("view");
  const viewMode: ViewMode = isViewMode(rawView) ? rawView : "blueprint";
  const { data, isLoading, error, refetch, runStatus } = useBlueprintData(runId, apiBase);
  useStitchPolling(apiBase);
  const setActiveStitchRun = useStitchStore((state) => state.setActiveRun);

  useEffect(() => {
    setActiveStitchRun(runId);
  }, [runId, setActiveStitchRun]);

  // ── Dashboard state: active module panel ──────────────────────────────
  const [activeModule, setActiveModule] = useState<ModuleId>("overview");

  // ── Traceability canvas state ─────────────────────────────────────────
  const [selectedNode, setSelectedNode] = useState<{ id: string, type: string } | null>(null);

  const setViewMode = useCallback(
    (mode: ViewMode) => {
      const params = new URLSearchParams(searchParams.toString());
      if (mode === "blueprint") {
        params.delete("view");
      } else {
        params.set("view", mode);
      }
      router.replace(`?${params.toString()}`, { scroll: false });
    },
    [router, searchParams],
  );

  // ── Lock URL to ?view=pipeline while run is active ────────────────────────
  useEffect(() => {
    if (
      (runStatus === "running" || runStatus === "pending") &&
      viewMode !== "pipeline"
    ) {
      setViewMode("pipeline");
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runStatus, viewMode]);

  if (runStatus === "running" || runStatus === "pending" || viewMode === "pipeline") {
    return (
      <div className="h-[calc(100vh-48px)]">
        <PipelineView runId={runId} apiBase={apiBase} />
      </div>
    );
  }

  if (isLoading) return <BlueprintSkeleton />;

  if (error || !data) {
    return (
      <div className="flex h-screen items-center justify-center" style={{ backgroundColor: "var(--page)" }}>
        <div className="space-y-4 text-center max-w-sm">
          <AlertCircle className="mx-auto h-10 w-10 text-red-400" />
          <p className="text-sm font-semibold text-slate-200">Failed to load blueprint</p>
          <p className="text-xs text-slate-400 leading-relaxed">{error ?? "No data returned from the server."}</p>
          <Button size="sm" variant="outline" onClick={refetch} className="mt-2">
            <RefreshCw className="mr-1.5 h-3 w-3" />
            Retry
          </Button>
        </div>
      </div>
    );
  }

  const projectTitle =
    (data.brief?.title as string | undefined) ??
    (data.meta.domain ? `${data.meta.domain} System` : null);

  function handleSelectNode(id: string, type: string) {
    setSelectedNode(id ? { id, type } : null);
  }

  return (
    <div className="flex h-full overflow-hidden bg-zinc-950 text-zinc-100 relative">
      <BlueprintSidebar 
        active={activeModule} 
        onSelect={setActiveModule} 
        data={data} 
        viewMode={viewMode}
        onViewChange={setViewMode}
      />
      
      <div className="flex-1 flex flex-col overflow-hidden relative">
        {/* ── Blueprint Dashboard View ── */}
        {viewMode === "blueprint" && (
          <motion.main
            key={activeModule}
            initial={{ opacity: 0, x: 12 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="flex-1 overflow-y-auto"
          >
            {activeModule === "overview" && <OverviewDashboard data={data} onSelectModule={setActiveModule} />}
            {activeModule === "stories" && (
              <StoryMasterDetail
                stories={data.stories}
                devPlan={data.devPlan}
                runId={runId}
                apiBase={apiBase}
              />
            )}
            {activeModule === "uiux" && data.uiuxPack && <UIUXPanel uiuxPack={data.uiuxPack} data={data} apiBase={apiBase} />}
            {activeModule === "technical" && data.devPlan && <TechnicalPanel devPlan={data.devPlan} />}
            {activeModule === "quality" && (
              <QualitySection
                qualityReport={data.qualityReport}
                qualityScore={data.qualityScore}
                iterNo={data.iterNo}
                loopHistory={data.loopHistory}
                gapReport={data.gapReport}
              />
            )}
            {activeModule === "artifacts" && (
              <ArtifactGrid artifacts={data.artifacts} runId={runId} apiBase={apiBase} />
            )}
            {activeModule === "prototype" && <PrototypePanel data={data} apiBase={apiBase} />}
          </motion.main>
        )}

      {/* ── God-Mode Spatial Traceability Canvas ── */}
      {viewMode === "traceability" && (
        <div className="flex-1 overflow-hidden relative bg-slate-950">
          <TraceabilityPanel
            data={data}
            selectedId={selectedNode?.id}
            onSelectNode={handleSelectNode}
            key="traceability_canvas"
          />

          <Omnibar data={data} onSelectNode={handleSelectNode} />

          <AnimatePresence>
            {selectedNode && (
              <MasterDrawer
                data={data}
                selectedNode={selectedNode}
                onClose={() => setSelectedNode(null)}
              />
            )}
          </AnimatePresence>
        </div>
      )}

      {/* ── Document View ── */}
      {viewMode === "document" && (
        <div className="flex-1 overflow-hidden">
          <DocumentView artifacts={data.artifacts} />
        </div>
      )}

      {/* ── Board View ── */}
      {viewMode === "board" && (
        <div className="flex-1 overflow-hidden">
          <StoryBoardView stories={data.stories} />
        </div>
      )}

      {/* ── Heatmap View ── */}
      {viewMode === "heatmap" && (
        <div className="flex-1 overflow-hidden relative">
          <HeatmapView stories={data.stories} qualityReport={data.qualityReport} />
        </div>
      )}
      </div>
    </div>
  );
}
