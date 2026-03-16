// apps/ui/src/components/pipeline/PipelineView.tsx
"use client";

import { useState, useMemo, useEffect, useRef } from "react";
import { PipelineTimeline } from "./PipelineTimeline";
import { AgentOutputFeed } from "./AgentOutputFeed";
import { RunIntelligence } from "./RunIntelligence";
import type { FallbackStats } from "./RunIntelligence";
import { ActiveAgentSpotlight } from "./ActiveAgentSpotlight";
import { CompletionCTA } from "./CompletionCTA";
import { usePipelineSSE } from "@/hooks/usePipelineSSE";
import { useRunStatus } from "@/hooks/useRunStatus";
import { useCheckpoints } from "@/hooks/useCheckpoints";
import { useNodeDebugState } from "@/hooks/useNodeDebugState";
import { useDebugStateSSE } from "@/hooks/useDebugStateSSE";
import { NODE_META, PIPELINE_NODES } from "@/types/pipeline";

type RS = Record<string, unknown>;

interface PipelineViewProps {
  runId: string;
  apiBase: string;
}

export function PipelineView({ runId, apiBase }: PipelineViewProps) {
  const { meta, sessionId } = useRunStatus(runId, apiBase);
  const { nodes, events, isConnected, isDone, uiProgress } = usePipelineSSE(
    sessionId,
    apiBase,
    runId,
  );
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const checkpoints = useCheckpoints(runId, apiBase, !isDone);
  const debugState = useNodeDebugState(runId, apiBase);
  const liveDebugState = useDebugStateSSE(runId, apiBase, selectedNodeId);

  // ── Auto-load checkpoint states for each completed node ──────────────────
  const [checkpointStates, setCheckpointStates] = useState<Record<string, RS>>({});
  const loadedRef = useRef<Set<string>>(new Set());

  function loadNodeState(nodeId: string) {
    if (loadedRef.current.has(nodeId)) return;
    loadedRef.current.add(nodeId);
    fetch(`${apiBase}/maf/debug/state/${runId}/${nodeId}`)
      .then(r => r.json())
      .then(j => {
        if (j.ok) {
          const state = (j.data?.state ?? j.data) as RS;
          setCheckpointStates(prev => ({ ...prev, [nodeId]: state }));
        }
      })
      .catch(() => { /* non-critical */ });
  }

  // While running: load each node's state as soon as its checkpoint summary appears
  useEffect(() => {
    const completedNodes = nodes.filter(n => n.status === "completed");
    for (const node of completedNodes) {
      const hasCheckpoint = checkpoints.some(c => c.node_id === node.id);
      if (hasCheckpoint) loadNodeState(node.id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodes, checkpoints, runId, apiBase]);

  // When the run finishes: fetch all checkpoints in one go and load any missing states
  // This covers the race where polling stopped before all summaries arrived.
  useEffect(() => {
    if (!isDone) return;
    fetch(`${apiBase}/maf/checkpoints/${runId}`)
      .then(r => r.json())
      .then(j => {
        if (!j.ok) return;
        const cps: Array<{ node_id: string }> = j.data?.checkpoints ?? [];
        for (const cp of cps) loadNodeState(cp.node_id);
      })
      .catch(() => { });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isDone, runId, apiBase]);

  // ── Fallback stats derived from checkpoint data (shown after SSE events stop) ──
  const fallbackStats = useMemo((): FallbackStats | null => {
    const compose = checkpointStates["Compose"] as RS | undefined;
    const validate = checkpointStates["Validate"] as RS | undefined;
    const business = checkpointStates["Business_Analyze"] as RS | undefined;
    const uiux = checkpointStates["UIUX_Design"] as RS | undefined;
    const leaddev = checkpointStates["LeadDev_Plan"] as RS | undefined;
    const rag = checkpointStates["RAG_Search"] as RS | undefined;
    const dda = checkpointStates["DDA_Prepare"] as RS | undefined;

    // Need at least one state to derive meaningful numbers
    if (!compose && !validate && !business) return null;

    const base = compose ?? validate ?? business!;
    const stories = Array.isArray(base.stories) ? (base.stories as unknown[]).length : 0;
    const uiuxPack = ((uiux?.uiux_pack ?? base.uiux_pack) as RS | undefined) ?? {};
    const screens = Array.isArray(uiuxPack.screens) ? (uiuxPack.screens as unknown[]).length : 0;
    const devPlan = ((leaddev?.dev_plan ?? base.dev_plan) as RS | undefined) ?? {};
    const endpoints = Array.isArray(devPlan.api_endpoints) ? (devPlan.api_endpoints as unknown[]).length : 0;
    const nfrs = Array.isArray(devPlan.nfr_controls) ? (devPlan.nfr_controls as unknown[]).length : 0;
    const ragCtx = ((rag?.context_pack ?? base.context_pack) as RS | undefined) ?? {};
    const ragHits = Array.isArray(ragCtx.hits) ? (ragCtx.hits as unknown[]).length
      : typeof ragCtx.count === "number" ? (ragCtx.count as number) : 0;
    const loopHistory = Array.isArray(base.loop_history) ? (base.loop_history as unknown[]).length : 0;
    const ddaDomain = (dda?.domain_pack as RS | undefined)?.domain as string | undefined;
    const domain = ddaDomain ?? (base.domain_pack as RS | undefined)?.domain as string | undefined ?? null;

    return { stories, ragHits, screens, endpoints, nfrs, iterNo: loopHistory, domain };
  }, [checkpointStates]);

  // ── Active / Next node ────────────────────────────────────────────────────
  const activeNode = nodes.find(n => n.status === "running") ?? null;
  const activeNodeMeta = activeNode
    ? NODE_META.find(m => m.id === activeNode.id) ?? null
    : null;
  const runningNodeLabel = activeNodeMeta?.label ?? activeNode?.id ?? null;

  const activeIdx = activeNode ? PIPELINE_NODES.indexOf(activeNode.id) : -1;
  const nextNodeId =
    activeIdx >= 0 && activeIdx + 1 < PIPELINE_NODES.length
      ? PIPELINE_NODES[activeIdx + 1]
      : null;
  const nextNodeMeta = nextNodeId
    ? NODE_META.find(m => m.id === nextNodeId) ?? null
    : null;

  function handleSelectNode(id: string) {
    setSelectedNodeId(id);
    const hasCheckpoint = checkpoints.some(c => c.node_id === id);
    if (hasCheckpoint) debugState.load(id);
  }

  const latestCheckpoint = checkpoints.at(-1) ?? null;

  // ── Quality snapshot (from clicked-node checkpoint, or latest available) ──
  const quality = useMemo(() => {
    if (!debugState.data?.state) return null;
    const s = debugState.data.state as RS;
    const qr = s.quality_report as RS | undefined;
    const gs = qr?.global_summary as RS | undefined;
    if (!gs) return null;
    const lh = (s.loop_history as unknown[]) ?? [];
    const lastLoop = lh.at(-1) as RS | undefined;
    const invest = (gs.avg_invest as number) ?? 0;
    const iso = (gs.avg_iso as number) ?? 0;
    return {
      avgInvest: invest,
      avgIso: iso,
      globalScore: (invest + iso) / 11,
      status: (gs.status as "pass" | "warn" | "fail") ?? null,
      iteration: lh.length,
      gapReason: (lastLoop?.reason as string | null) ?? null,
    };
  }, [debugState.data]);

  return (
    <div className="flex h-full flex-col overflow-hidden" style={{ backgroundColor: "var(--page)", color: "var(--text-1)" }}>

      {/* ── Spotlight Header ──────────────────────────────────────────────────────── */}
      <ActiveAgentSpotlight
        activeNode={activeNode}
        label={runningNodeLabel}
        uiMessage={uiProgress?.message}
        isDone={isDone}
        isConnected={isConnected}
        meta={meta}
        nextNodeLabel={nextNodeMeta?.label ?? null}
        runId={runId}
      />

      {/* ── Horizontal Progress Timeline ────────────────────────────────────────── */}
      <PipelineTimeline
        nodes={nodes}
        selectedNodeId={selectedNodeId}
        onSelectNode={handleSelectNode}
      />

      {/* ── Main Workspace ──────────────────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden relative" style={{ backgroundColor: "#02040a" /* Super dark premium terminal background */ }}>

        {/* Center: Full-width Immersive Terminal Output */}
        <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
          <div className="border-b px-6 py-4 shrink-0 flex items-center justify-between" style={{ backgroundColor: "rgba(5, 8, 15, 0.6)", borderColor: "var(--border)", backdropFilter: "blur(12px)" }}>
            <div className="flex items-center gap-2.5">
              <div className="w-2 h-2 rounded-full bg-accent animate-pulse" style={{ boxShadow: "0 0 10px var(--accent)" }} />
              <h2 className="text-sm font-bold text-text-1 font-mono tracking-tight uppercase">Terminal Output Feed</h2>
              <span className="text-text-5 text-xs font-mono opacity-80 pl-2 border-l border-border-default/40">— SYSTEM LOGS</span>
            </div>
          </div>
          <div className="flex-1 overflow-hidden px-4 py-2">
            <AgentOutputFeed
              nodes={nodes}
              checkpointStates={checkpointStates}
              uiProgress={uiProgress}
              liveStats={liveDebugState?.latest ?? null}
            />
          </div>
        </div>

        {/* Right: Floating/Sliding Run Intelligence HUD */}
        <RunIntelligence
          meta={meta}
          latestCheckpoint={latestCheckpoint}
          quality={quality}
          runId={runId}
          apiBase={apiBase}
          liveEvent={liveDebugState?.latest ?? null}
          fallbackStats={fallbackStats}
          activeNodeId={activeNode?.id ?? null}
          nodesCompleted={nodes.filter(n => n.status === "completed").length}
          isDone={isDone}
        />
      </div>

      {/* ── Completion CTA ────────────────────────────────────────────────── */}
      {isDone && <CompletionCTA runId={runId} apiBase={apiBase} stats={fallbackStats ? {
        stories: fallbackStats.stories,
        screens: fallbackStats.screens,
        endpoints: fallbackStats.endpoints,
        qualityPct: undefined,
        domain: fallbackStats.domain,
      } : null} />}
    </div>
  );
}
