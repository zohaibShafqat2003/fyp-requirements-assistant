// apps/ui/src/components/pipeline/PipelineView.tsx
"use client";

import { useState, useMemo, useEffect, useRef } from "react";
import { AgentOutputFeed } from "./AgentOutputFeed";
import { RunIntelligence } from "./RunIntelligence";
import type { FallbackStats } from "./RunIntelligence";
import { PipelineNodeRail } from "./PipelineNodeRail";
import { CompletionCTA } from "./CompletionCTA";
import { ActiveAgentSpotlight } from "./ActiveAgentSpotlight";
import { usePipelineSSE } from "@/hooks/usePipelineSSE";
import { useRunStatus } from "@/hooks/useRunStatus";
import { useCheckpoints } from "@/hooks/useCheckpoints";
import { useNodeDebugState } from "@/hooks/useNodeDebugState";
import { useNodeDebugDiff } from "@/hooks/useNodeDebugDiff";
import { useNodeDebugRag } from "@/hooks/useNodeDebugRag";
import { useDebugStateSSE } from "@/hooks/useDebugStateSSE";
import { NODE_META, PIPELINE_NODES } from "@/types/pipeline";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";
import { extractGovernanceMetrics } from "@/lib/pipeline/governance";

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
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);

  const checkpoints = useCheckpoints(runId, apiBase, !isDone);
  const debugState = useNodeDebugState(runId, apiBase);
  const debugDiff = useNodeDebugDiff(runId, apiBase);
  const debugRag = useNodeDebugRag(runId, apiBase);
  const [activeDebugTab, setActiveDebugTab] = useState<"state" | "diff" | "rag">("state");
  // Always track the running node's live state; user-selected node takes priority
  const runningNodeId = nodes.find(n => n.status === "running")?.id ?? null;
  const liveDebugState = useDebugStateSSE(runId, apiBase, selectedNodeId ?? runningNodeId);

  // ── Auto-load checkpoint states for each completed node ────────────────────
  const [checkpointStates, setCheckpointStates] = useState<Record<string, RS>>({});
  const loadedRef = useRef<Set<string>>(new Set());

  function loadNodeState(nodeId: string) {
    if (loadedRef.current.has(nodeId)) return;
    loadedRef.current.add(nodeId);
    fetch(withApiBase(apiBase, API_ROUTES.maf.debugState(runId, nodeId)))
      .then(r => r.json())
      .then(j => {
        if (j.ok) {
          const state = (j.data?.state ?? j.data) as RS;
          setCheckpointStates(prev => ({ ...prev, [nodeId]: state }));
        }
      })
      .catch(() => { /* non-critical */ });
  }

  useEffect(() => {
    const completedNodes = nodes.filter(n => n.status === "completed");
    for (const node of completedNodes) {
      const hasCheckpoint = checkpoints.some(c => c.node_id === node.id);
      if (hasCheckpoint) loadNodeState(node.id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodes, checkpoints, runId, apiBase]);

  useEffect(() => {
    if (!isDone) return;
    fetch(withApiBase(apiBase, API_ROUTES.maf.checkpoints(runId)))
      .then(r => r.json())
      .then(j => {
        if (!j.ok) return;
        const cps: Array<{ node_id: string }> = j.data?.checkpoints ?? [];
        for (const cp of cps) loadNodeState(cp.node_id);
      })
      .catch(() => { });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isDone, runId, apiBase]);

  useEffect(() => {
    if (process.env.NODE_ENV !== "development") return;
    let cancelled = false;
    async function checkAlignment() {
      const checks: Array<[string, string]> = [
        ["run_meta", withApiBase(apiBase, API_ROUTES.runs.meta(runId))],
        ["maf_checkpoints", withApiBase(apiBase, API_ROUTES.maf.checkpoints(runId))],
        ["maf_bundle", withApiBase(apiBase, API_ROUTES.maf.bundle(runId))],
      ];
      for (const [name, url] of checks) {
        try {
          const res = await fetch(url, { method: "GET" });
          if (!res.ok && !cancelled) {
            // eslint-disable-next-line no-console
            console.warn(`[alignment-check] ${name} returned ${res.status} at ${url}`);
          }
        } catch (err) {
          if (!cancelled) {
            // eslint-disable-next-line no-console
            console.warn(`[alignment-check] ${name} failed at ${url}`, err);
          }
        }
      }
    }
    checkAlignment();
    return () => {
      cancelled = true;
    };
  }, [runId, apiBase]);

  // ── Fallback stats ─────────────────────────────────────────────────────────
  const fallbackStats = useMemo((): FallbackStats | null => {
    const compose  = checkpointStates["Compose"]          as RS | undefined;
    const validate = checkpointStates["Validate"]         as RS | undefined;
    const gapApply = checkpointStates["Gap_Apply"]        as RS | undefined;
    const business = checkpointStates["Business_Analyze"] as RS | undefined;
    const uiux     = checkpointStates["UIUX_Design"]      as RS | undefined;
    const leaddev  = checkpointStates["LeadDev_Plan"]     as RS | undefined;
    const rag      = checkpointStates["RAG_Search"]       as RS | undefined;
    const dda      = checkpointStates["DDA_Prepare"]      as RS | undefined;

    if (!compose && !validate && !business) return null;

    const base = compose ?? validate ?? business!;
    const stories   = Array.isArray(base.stories) ? (base.stories as unknown[]).length : 0;
    const uiuxPack  = ((uiux?.uiux_pack ?? base.uiux_pack) as RS | undefined) ?? {};
    const screens   = Array.isArray(uiuxPack.screens) ? (uiuxPack.screens as unknown[]).length : 0;
    const devPlan   = ((leaddev?.dev_plan ?? base.dev_plan) as RS | undefined) ?? {};
    const endpoints = Array.isArray(devPlan.api_endpoints) ? (devPlan.api_endpoints as unknown[]).length : 0;
    const models    = Array.isArray(devPlan.data_models) ? (devPlan.data_models as unknown[]).length : 0;
    const tasks     = Array.isArray(devPlan.tasks) ? (devPlan.tasks as unknown[]).length : 0;
    const nfrs      = Array.isArray(devPlan.nfr_controls) ? (devPlan.nfr_controls as unknown[]).length : 0;
    const ragCtx    = ((rag?.context_pack ?? base.context_pack) as RS | undefined) ?? {};
    const ragHits   = Array.isArray(ragCtx.hits) ? (ragCtx.hits as unknown[]).length
      : typeof ragCtx.count === "number" ? (ragCtx.count as number) : 0;
    const loopHistory  = Array.isArray(base.loop_history) ? (base.loop_history as unknown[]).length : 0;
    const ddaDomain    = (dda?.domain_pack as RS | undefined)?.domain as string | undefined;
    const domain       = ddaDomain ?? (base.domain_pack as RS | undefined)?.domain as string | undefined ?? null;

    const govState = (validate ?? gapApply ?? compose ?? business ?? {}) as RS;
    const gm = extractGovernanceMetrics(govState);

    return {
      stories,
      ragHits,
      screens,
      endpoints,
      models,
      tasks,
      nfrs,
      iterNo: loopHistory,
      domain,
      officialQualityScore: gm.officialQualityScore,
      coverageAdjustedScore: gm.coverageAdjustedScore,
      repairAdviceCount: gm.repairAdviceCount,
      patchAccepted: gm.patchAccepted,
      gapsBefore: gm.gapsBefore,
      gapsAfter: gm.gapsAfter,
      finalDecision: gm.finalDecision,
      finalGuard: gm.finalGuard,
      bestEffort: gm.bestEffort,
    };
  }, [checkpointStates]);

  // ── Active / Next node ─────────────────────────────────────────────────────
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
    if (hasCheckpoint) {
      debugState.load(id);
      debugDiff.load(id);
      debugRag.load(id);
    }
  }

  const latestCheckpoint = checkpoints.at(-1) ?? null;

  // ── Quality snapshot ───────────────────────────────────────────────────────
  const quality = useMemo(() => {
    if (!debugState.data?.state) return null;
    const s = debugState.data.state as RS;
    const qr = s.quality_report as RS | undefined;
    const gs = qr?.global_summary as RS | undefined;
    if (!gs) return null;
    const lh = (s.loop_history as unknown[]) ?? [];
    const lastLoop = lh.at(-1) as RS | undefined;
    const invest = (gs.avg_invest as number) ?? 0;
    const iso    = (gs.avg_iso as number) ?? 0;
    return {
      avgInvest:   invest,
      avgIso:      iso,
      globalScore: (invest + iso) / 11,
      status:      (gs.status as "pass" | "warn" | "fail") ?? null,
      iteration:   lh.length,
      gapReason:   (lastLoop?.reason as string | null) ?? null,
    };
  }, [debugState.data]);

  return (
    <div
      className="flex h-full flex-col overflow-hidden"
      style={{ backgroundColor: "var(--page)", color: "var(--text-1)" }}
    >
      {/* ── Slim Status Header ──────────────────────────────────────────────── */}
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

      {/* ── 3-Column Body ───────────────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden" style={{ backgroundColor: "var(--page)" }}>

        {/* Left: Vertical Node Rail */}
        <PipelineNodeRail
          nodes={nodes}
          selectedNodeId={selectedNodeId}
          onSelectNode={handleSelectNode}
          hoveredNodeId={hoveredNodeId}
          setHoveredNodeId={setHoveredNodeId}
        />

        {/* Center: Agent Output Feed */}
        <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
          {/* Center topbar */}
          <div
            className="shrink-0 px-5 py-3 flex items-center justify-between bg-page/70"
            style={{ borderBottom: "1px solid rgba(255,255,255,0.07)", backdropFilter: "blur(12px)" }}
          >
            <div className="flex items-center gap-2.5">
              <div className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse"
                style={{ boxShadow: "0 0 8px var(--accent)" }} />
              <h2 className="text-[11px] font-bold text-text-2 font-mono tracking-widest uppercase">
                Terminal Output Feed
              </h2>
              <span className="text-text-5 text-[10px] font-mono opacity-70 pl-2"
                style={{ borderLeft: "1px solid rgba(255,255,255,0.07)" }}>
                — SYSTEM LOGS
              </span>
            </div>
            {selectedNodeId && (
              <button
                onClick={() => setSelectedNodeId(null)}
                className="text-[10px] text-text-5 hover:text-text-3 transition-colors px-2 py-1 rounded"
                style={{ border: "1px solid rgba(255,255,255,0.07)" }}
              >
                ✕ Clear selection
              </button>
            )}
          </div>

          {selectedNodeId && (
            <div
              className="shrink-0 px-4 py-3"
              style={{ borderBottom: "1px solid rgba(255,255,255,0.07)", backgroundColor: "rgba(255,255,255,0.02)" }}
            >
              <div className="flex items-center justify-between mb-2">
                <p className="text-[11px] font-semibold text-text-2">Debug Inspector: {selectedNodeId}</p>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => setActiveDebugTab("state")}
                    className={`text-[10px] px-2 py-1 rounded ${activeDebugTab === "state" ? "bg-white/15 text-white" : "text-text-5"}`}
                  >
                    State
                  </button>
                  <button
                    onClick={() => setActiveDebugTab("diff")}
                    className={`text-[10px] px-2 py-1 rounded ${activeDebugTab === "diff" ? "bg-white/15 text-white" : "text-text-5"}`}
                  >
                    Diff
                  </button>
                  <button
                    onClick={() => setActiveDebugTab("rag")}
                    className={`text-[10px] px-2 py-1 rounded ${activeDebugTab === "rag" ? "bg-white/15 text-white" : "text-text-5"}`}
                  >
                    RAG
                  </button>
                </div>
              </div>

              <div className="max-h-52 overflow-auto rounded border border-white/10 bg-black/30 p-2">
                {activeDebugTab === "state" && (
                  <pre className="text-[10px] text-slate-200 whitespace-pre-wrap">
                    {debugState.loading
                      ? "Loading state..."
                      : debugState.error
                        ? debugState.error
                        : JSON.stringify(debugState.data, null, 2)}
                  </pre>
                )}
                {activeDebugTab === "diff" && (
                  <pre className="text-[10px] text-slate-200 whitespace-pre-wrap">
                    {debugDiff.loading
                      ? "Loading diff..."
                      : debugDiff.error
                        ? debugDiff.error
                        : JSON.stringify(debugDiff.data, null, 2)}
                  </pre>
                )}
                {activeDebugTab === "rag" && (
                  <pre className="text-[10px] text-slate-200 whitespace-pre-wrap">
                    {debugRag.loading
                      ? "Loading rag evidence..."
                      : debugRag.error
                        ? debugRag.error
                        : JSON.stringify(debugRag.data, null, 2)}
                  </pre>
                )}
              </div>
            </div>
          )}

          {/* Feed — min-h-0 + flex-col so inner overflow-y-auto can scroll */}
          <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
            <AgentOutputFeed
              nodes={nodes}
              checkpointStates={checkpointStates}
              uiProgress={uiProgress}
              liveStats={liveDebugState?.latest ?? null}
              hoveredNodeId={hoveredNodeId}
            />
          </div>
        </main>

        {/* Right: Run Intelligence (proper aside, no absolute) */}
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

      {/* ── Completion CTA ─────────────────────────────────────────────────── */}
      {isDone && (
        <CompletionCTA runId={runId} apiBase={apiBase} stats={fallbackStats ? {
          stories:    fallbackStats.stories,
          screens:    fallbackStats.screens,
          endpoints:  fallbackStats.endpoints,
          qualityPct: undefined,
          domain:     fallbackStats.domain,
        } : null} />
      )}
    </div>
  );
}
