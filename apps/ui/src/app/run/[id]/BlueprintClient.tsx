// apps/ui/src/app/run/[id]/BlueprintClient.tsx
"use client";

import { useState, useCallback, useEffect } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { AlertCircle, RefreshCw } from "lucide-react";
import { useBlueprintData } from "@/hooks/useBlueprintData";
import { BlueprintHeader } from "@/components/blueprint/BlueprintHeader";
import { BlueprintSidebar } from "@/components/blueprint/BlueprintSidebar";
import { BlueprintSkeleton } from "@/components/blueprint/BlueprintSkeleton";
import { PlaceholderPanel } from "@/components/blueprint/PlaceholderPanel";
import { StoryTable } from "@/components/blueprint/StoryTable";
import { UIUXPanel } from "@/components/blueprint/UIUXPanel";
import { TechnicalPanel } from "@/components/blueprint/TechnicalPanel";
import { QualitySection } from "@/components/blueprint/QualitySection";
import { ArtifactGrid } from "@/components/blueprint/ArtifactGrid";
import { TraceabilityPanel } from "@/components/blueprint/TraceabilityPanel";
import { ViewModeToggle } from "@/components/blueprint/ViewModeToggle";
import { DocumentView } from "@/components/blueprint/DocumentView";
import { StoryBoardView } from "@/components/blueprint/StoryBoardView";
import { HeatmapView } from "@/components/blueprint/HeatmapView";
import { PipelineView } from "@/components/pipeline/PipelineView";
import { Button } from "@/components/ui/button";
import type { ModuleId, ViewMode } from "@/types/blueprint";

const VIEW_MODES: ViewMode[] = ["blueprint", "document", "board", "heatmap", "pipeline"];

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

  // All hooks must be declared before any conditional returns
  const [activeModule, setActiveModule] = useState<ModuleId>("stories");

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
  // This ensures that when the run completes, viewMode is already "pipeline"
  // so the PipelineView stays visible with the CompletionCTA. The user must
  // explicitly click a button (View Artefacts, etc.) to leave the pipeline view.
  useEffect(() => {
    if (
      (runStatus === "running" || runStatus === "pending") &&
      viewMode !== "pipeline"
    ) {
      setViewMode("pipeline");
    }
  // Only re-run when status or viewMode changes — setViewMode is stable
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runStatus, viewMode]);

  // ── While the pipeline is actively running, show live visualization ─
  // Also keep showing it after completion (viewMode === "pipeline") so
  // the CompletionCTA is visible and the user can click to explore results.
  // Only leave this view when the user navigates to a different view tab.
  if (runStatus === "running" || runStatus === "pending" || viewMode === "pipeline") {
    return (
      <div className="h-[calc(100vh-48px)]">
        <PipelineView runId={runId} apiBase={apiBase} />
      </div>
    );
  }

  // ── Loading state (after run complete, while blueprint data loads) ───
  if (isLoading) return <BlueprintSkeleton />;

  // ── Error state ──────────────────────────────────────────────────────
  if (error || !data) {
    return (
      <div className="flex h-screen items-center justify-center" style={{ backgroundColor: "var(--page)" }}>
        <div className="space-y-4 text-center max-w-sm">
          <AlertCircle className="mx-auto h-10 w-10 text-red-400" />
          <p className="text-sm font-semibold text-slate-200">
            Failed to load blueprint
          </p>
          <p className="text-xs text-slate-400 leading-relaxed">
            {error ?? "No data returned from the server."}
          </p>
          <Button size="sm" variant="outline" onClick={refetch} className="mt-2">
            <RefreshCw className="mr-1.5 h-3 w-3" />
            Retry
          </Button>
        </div>
      </div>
    );
  }

  // ── Derive project title from brief or domain ────────────────────────
  const projectTitle =
    (data.brief?.title as string | undefined) ??
    (data.meta.domain ? `${data.meta.domain} System` : null);

  // ── Render the active module panel ──────────────────────────────────
  function renderContent() {
    switch (activeModule) {
      case "stories":
        return (
          <StoryTable
            stories={data!.stories}
            devPlan={data!.devPlan}
            runId={runId}
            apiBase={apiBase}
          />
        );

      case "uiux":
        return data!.uiuxPack ? (
          <UIUXPanel uiuxPack={data!.uiuxPack} />
        ) : (
          <PlaceholderPanel moduleId="uiux" />
        );

      case "technical":
        return data!.devPlan ? (
          <TechnicalPanel devPlan={data!.devPlan} />
        ) : (
          <PlaceholderPanel moduleId="technical" />
        );

      case "quality":
        return (
          <QualitySection
            qualityScore={data!.qualityScore}
            iterNo={data!.iterNo}
            loopHistory={data!.loopHistory}
            qualityReport={data!.qualityReport}
            gapReport={data!.gapReport}
          />
        );

      case "artifacts":
        return (
          <ArtifactGrid
            artifacts={data!.artifacts}
            runId={data!.meta.run_id}
          />
        );

      case "traceability":
        return <TraceabilityPanel data={data!} />;
    }
  }

  const viewModeSlot = (
    <ViewModeToggle current={viewMode} onChange={setViewMode} />
  );

  // ── Full layout ──────────────────────────────────────────────────────
  return (
    <div className="flex h-screen flex-col overflow-hidden" style={{ backgroundColor: "var(--nav)", color: "var(--text-1)" }}>
      <BlueprintHeader
        meta={data.meta}
        projectTitle={projectTitle}
        storyCount={data.stories.length}
        viewModeSlot={viewModeSlot}
      />

      {/* Blueprint mode: sidebar + module panel */}
      {viewMode === "blueprint" && (
        <div className="flex flex-1 overflow-hidden">
          <BlueprintSidebar
            active={activeModule}
            onSelect={setActiveModule}
            data={data}
          />
          <main className="flex-1 overflow-y-auto">
            {renderContent()}
          </main>
        </div>
      )}

      {/* Document mode: rendered SRS markdown */}
      {viewMode === "document" && (
        <div className="flex-1 overflow-hidden">
          <DocumentView artifacts={data.artifacts} />
        </div>
      )}

      {/* Board mode: kanban by journey */}
      {viewMode === "board" && (
        <div className="flex-1 overflow-hidden">
          <StoryBoardView stories={data.stories} />
        </div>
      )}

      {/* Heatmap mode: story quality grid */}
      {viewMode === "heatmap" && (
        <div className="flex-1 overflow-hidden">
          <HeatmapView stories={data.stories} qualityReport={data.qualityReport} />
        </div>
      )}
    </div>
  );
}
