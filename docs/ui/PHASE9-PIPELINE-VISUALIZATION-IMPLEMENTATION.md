# Phase 9 — Live Pipeline Visualization

> Historical note (2026-04-14): This document preserves the original Phase 9 design snapshot.
> Current runtime UI has evolved in later phases: `Prompt Hash` tab was removed from `NodeConsole`.
> Current tabs are `Live Stream`, `Live State`, `Checkpoint JSON`, and `Metadata`.

## What This Phase Builds

A **3-column live execution screen** that automatically activates while a run is `running` or `pending`.
It turns the "generate → wait" experience into "generate → observe and trust":

- **Left** — Pipeline Timeline: node-by-node progression with latency + status
- **Center** — Node Console: live trace stream, checkpoint JSON, run metadata
- **Right** — Run Intelligence: domain, RAG, quality, iteration signals

When the run reaches `complete` the screen fades out and the normal Blueprint view takes over.

---

## Backend Reality Check

No new backend endpoints are required. Everything is covered by what already exists:

| Purpose | Endpoint | Notes |
|---|---|---|
| Get `session_id` + initial metadata | `GET /runs/{run_id}` | Poll every 3 s while running |
| Live trace stream | `GET /trace/{session_id}/stream` | SSE; requires session_id from above |
| List completed checkpoints | `GET /maf/checkpoints/{run_id}` | Poll every 3 s |
| Inspect a completed node's state | `GET /maf/debug/state/{run_id}/{node_id}` | On-demand REST call |

### Existing SSE event types (from trace stream)

```ts
// All events come as: event: trace\ndata: {...}\n\n
type TraceEventType =
  | "step_started"      // { ts, run_id, step_name }
  | "step_completed"    // { ts, run_id, step_name, state_sha256 }
  | "step_failed"       // { ts, run_id, step_name, error_type, error_message }
  | "run_completed"     // { ts, run_id, status, latest_checkpoint_node_id }
  | "run_failed"        // { ts, run_id, ... }
  // af diagnostics — safe to ignore for display
  | "af.shadow_compare"
  | string;             // any future emit_trace events
```

### Node ID constants (canonical runner order)

```ts
export const PIPELINE_NODES = [
  "NodeA",           // Entity Extraction
  "NodeB",           // Relationship Mapping
  "DDA_Prepare",     // Domain Detection
  "RAG_Search",      // Context Search
  "System_Analyze",  // System Analyst
  "Business_Analyze",// Business Analyst
  "UIUX_Design",     // UI/UX Agent
  "LeadDev_Plan",    // Lead Developer
  "Validate",        // INVEST/ISO Validator
  "Gap_Apply",       // Gap Improvement Loop
  "Compose",         // Artifact Generation
] as const;

export type PipelineNodeId = typeof PIPELINE_NODES[number];
```

### Checkpoint state shape (from `GET /maf/debug/state/{run_id}/{node_id}`)

```ts
interface CheckpointStateResponse {
  run_id: string;
  node_id: string;
  idx: number;
  state_sha256: string;
  created_at: string;
  state: {
    run_id: string;
    session_id: string;
    brief: Record<string, unknown>;
    context_pack?: {
      domain?: string;
      domain_confidence?: number;
      rag_hits?: { count: number; manifest_hash: string; };
      personas?: string[];
      journeys?: string[];
      constraints?: string[];
    };
    stories?: unknown[];
    uiux_pack?: unknown;
    dev_plan?: unknown;
    quality_report?: {
      global_summary: { avg_invest: number; avg_iso: number; status: string; };
      story_scores: unknown[];
    };
    loop_history?: Array<{
      iter_no: number;
      decision: string;
      reason: string | null;
      quality_score: number | null;
    }>;
    routing?: { decision: string; reason: string | null; };
    notes?: string[];
    pins?: {
      workflow_version?: string;
      prompts_version?: string;
      model_id?: string;
      seed?: number;
      temperature?: number;
    };
  };
}
```

---

## New Types File

**`apps/ui/src/types/pipeline.ts`**

```ts
import type { PipelineNodeId } from "@/types/pipeline";

export const PIPELINE_NODES = [
  "NodeA", "NodeB", "DDA_Prepare", "RAG_Search",
  "System_Analyze", "Business_Analyze", "UIUX_Design",
  "LeadDev_Plan", "Validate", "Gap_Apply", "Compose",
] as const;

export type PipelineNodeId = typeof PIPELINE_NODES[number];

export type NodeStatus = "pending" | "running" | "completed" | "failed";

export interface NodeMeta {
  id: PipelineNodeId;
  label: string;
  layer: string;          // e.g. "Entity", "Domain", "Agent", "Quality"
}

export const NODE_META: NodeMeta[] = [
  { id: "NodeA",            label: "Entity Extraction",     layer: "Extraction" },
  { id: "NodeB",            label: "Relationship Mapping",  layer: "Extraction" },
  { id: "DDA_Prepare",      label: "Domain Detection",      layer: "Domain" },
  { id: "RAG_Search",       label: "RAG Context Search",    layer: "Domain" },
  { id: "System_Analyze",   label: "System Analyst",        layer: "Agent" },
  { id: "Business_Analyze", label: "Business Analyst",      layer: "Agent" },
  { id: "UIUX_Design",      label: "UI/UX Agent",           layer: "Agent" },
  { id: "LeadDev_Plan",     label: "Lead Developer",        layer: "Agent" },
  { id: "Validate",         label: "Validator",             layer: "Quality" },
  { id: "Gap_Apply",        label: "Gap Apply",             layer: "Quality" },
  { id: "Compose",          label: "Compose Bundle",        layer: "Output" },
];

export interface TraceEvent {
  type: string;
  ts?: string;
  run_id?: string;
  step_name?: string;
  state_sha256?: string;
  error_type?: string;
  error_message?: string;
  latest_checkpoint_node_id?: string;
  [key: string]: unknown;
}

export interface NodeState {
  id: PipelineNodeId;
  status: NodeStatus;
  startedAt?: string;
  completedAt?: string;
  latencyMs?: number;
  stateSha256?: string;
  errorMessage?: string;
}

export interface CheckpointSummary {
  idx: number;
  node_id: string;
  state_sha256: string;
  created_at: string;
}
```

---

## New Hooks

### 9.1 `usePipelineSSE`

**`apps/ui/src/hooks/usePipelineSSE.ts`**

Connects to the existing SSE trace stream and derives `NodeState[]`.

```ts
"use client";
import { useEffect, useState, useCallback } from "react";
import type { TraceEvent, NodeState, PipelineNodeId } from "@/types/pipeline";
import { PIPELINE_NODES } from "@/types/pipeline";

function initNodes(): NodeState[] {
  return PIPELINE_NODES.map((id) => ({ id, status: "pending" }));
}

export interface UsePipelineSSEResult {
  nodes: NodeState[];
  events: TraceEvent[];
  isConnected: boolean;
  isDone: boolean;
}

export function usePipelineSSE(
  sessionId: string | null,
  apiBase: string,
): UsePipelineSSEResult {
  const [nodes, setNodes] = useState<NodeState[]>(initNodes());
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isDone, setIsDone] = useState(false);

  const applyEvent = useCallback((ev: TraceEvent) => {
    setEvents((prev) => [...prev.slice(-199), ev]); // keep last 200 events

    if (ev.type === "step_started" && ev.step_name) {
      const id = ev.step_name as PipelineNodeId;
      setNodes((prev) =>
        prev.map((n) =>
          n.id === id
            ? { ...n, status: "running", startedAt: ev.ts }
            : n,
        ),
      );
    }

    if (ev.type === "step_completed" && ev.step_name) {
      const id = ev.step_name as PipelineNodeId;
      setNodes((prev) =>
        prev.map((n) => {
          if (n.id !== id) return n;
          const latencyMs =
            n.startedAt && ev.ts
              ? new Date(ev.ts).getTime() - new Date(n.startedAt).getTime()
              : undefined;
          return {
            ...n,
            status: "completed",
            completedAt: ev.ts,
            latencyMs,
            stateSha256: ev.state_sha256,
          };
        }),
      );
    }

    if (ev.type === "step_failed" && ev.step_name) {
      const id = ev.step_name as PipelineNodeId;
      setNodes((prev) =>
        prev.map((n) =>
          n.id === id
            ? { ...n, status: "failed", errorMessage: ev.error_message }
            : n,
        ),
      );
    }

    if (ev.type === "run_completed" || ev.type === "run_failed") {
      setIsDone(true);
    }
  }, []);

  useEffect(() => {
    if (!sessionId) return;

    const url = `${apiBase}/trace/${sessionId}/stream`;
    const es = new EventSource(url);

    es.addEventListener("trace", (e: MessageEvent) => {
      try {
        const ev = JSON.parse(e.data) as TraceEvent;
        applyEvent(ev);
      } catch {
        // malformed event — ignore
      }
    });

    es.onopen = () => setIsConnected(true);
    es.onerror = () => setIsConnected(false);

    return () => es.close();
  }, [sessionId, apiBase, applyEvent]);

  return { nodes, events, isConnected, isDone };
}
```

### 9.2 `useRunStatus`

**`apps/ui/src/hooks/useRunStatus.ts`**

Polls `GET /runs/{run_id}` every 3 s while the run is not terminal.

```ts
"use client";
import { useEffect, useState, useRef } from "react";
import type { RunMeta } from "@/types/blueprint";

interface RunStatusResult {
  meta: RunMeta | null;
  sessionId: string | null;
  isLoading: boolean;
}

export function useRunStatus(runId: string, apiBase: string): RunStatusResult {
  const [meta, setMeta] = useState<RunMeta | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    async function poll() {
      try {
        const res = await fetch(`${apiBase}/runs/${runId}`);
        const json = await res.json();
        if (json.ok) {
          setMeta(json.data);
          setSessionId(json.data.session_id);
          // Stop polling once terminal
          if (
            json.data.status === "complete" ||
            json.data.status === "error" ||
            json.data.status === "failed"
          ) {
            if (intervalRef.current) clearInterval(intervalRef.current);
          }
        }
      } finally {
        setIsLoading(false);
      }
    }

    poll();
    intervalRef.current = setInterval(poll, 3000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [runId, apiBase]);

  return { meta, sessionId, isLoading };
}
```

### 9.3 `useCheckpoints`

**`apps/ui/src/hooks/useCheckpoints.ts`**

Polls `GET /maf/checkpoints/{run_id}` every 3 s.

```ts
"use client";
import { useEffect, useState, useRef } from "react";
import type { CheckpointSummary } from "@/types/pipeline";

export function useCheckpoints(runId: string, apiBase: string, active: boolean) {
  const [checkpoints, setCheckpoints] = useState<CheckpointSummary[]>([]);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!active) return;
    async function poll() {
      try {
        const res = await fetch(`${apiBase}/maf/checkpoints/${runId}`);
        const json = await res.json();
        if (json.ok) setCheckpoints(json.data.checkpoints ?? []);
      } catch { /* ignore */ }
    }
    poll();
    intervalRef.current = setInterval(poll, 3000);
    return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
  }, [runId, apiBase, active]);

  return checkpoints;
}
```

### 9.4 `useNodeDebugState`

**`apps/ui/src/hooks/useNodeDebugState.ts`**

On-demand: fetch `GET /maf/debug/state/{run_id}/{node_id}` when user selects a node.

```ts
"use client";
import { useState, useCallback } from "react";

export interface NodeDebugState {
  loading: boolean;
  data: Record<string, unknown> | null;
  error: string | null;
  nodeId: string | null;
}

export function useNodeDebugState(runId: string, apiBase: string) {
  const [state, setState] = useState<NodeDebugState>({
    loading: false, data: null, error: null, nodeId: null,
  });

  const load = useCallback(async (nodeId: string) => {
    setState({ loading: true, data: null, error: null, nodeId });
    try {
      const res = await fetch(`${apiBase}/maf/debug/state/${runId}/${nodeId}`);
      const json = await res.json();
      if (json.ok) {
        setState({ loading: false, data: json.data, error: null, nodeId });
      } else {
        setState({ loading: false, data: null, error: `No checkpoint yet for ${nodeId}`, nodeId });
      }
    } catch (e) {
      setState({ loading: false, data: null, error: String(e), nodeId });
    }
  }, [runId, apiBase]);

  return { ...state, load };
}
```

---

## New Components

### 9.5 `NodeCard.tsx`

**`apps/ui/src/components/pipeline/NodeCard.tsx`**

```tsx
"use client";
import { CheckCircle2, Loader2, AlertCircle, Circle, Clock, Hash } from "lucide-react";
import type { NodeState, NodeMeta } from "@/types/pipeline";

interface NodeCardProps {
  node: NodeState;
  meta: NodeMeta;
  isSelected: boolean;
  onSelect: () => void;
}

function StatusIcon({ status }: { status: NodeState["status"] }) {
  switch (status) {
    case "running":
      return <Loader2 className="h-3.5 w-3.5 text-blue-400 animate-spin" />;
    case "completed":
      return <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />;
    case "failed":
      return <AlertCircle className="h-3.5 w-3.5 text-red-400" />;
    default:
      return <Circle className="h-3.5 w-3.5 text-slate-600" />;
  }
}

export function NodeCard({ node, meta, isSelected, onSelect }: NodeCardProps) {
  const isRunning = node.status === "running";
  const isCompleted = node.status === "completed";
  const isFailed = node.status === "failed";

  return (
    <button
      onClick={onSelect}
      className={[
        "w-full rounded-lg border px-3 py-2.5 text-left transition-colors",
        isSelected
          ? "border-indigo-500/60 bg-indigo-900/30"
          : isRunning
          ? "border-blue-500/50 bg-blue-900/20 animate-pulse"
          : isCompleted
          ? "border-emerald-700/40 bg-emerald-900/10 hover:border-emerald-600/60"
          : isFailed
          ? "border-red-700/40 bg-red-900/10"
          : "border-slate-700/40 bg-slate-800/30 hover:border-slate-600/60",
      ].join(" ")}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <StatusIcon status={node.status} />
          <span
            className={[
              "text-xs font-medium truncate",
              isRunning ? "text-blue-300"
              : isCompleted ? "text-emerald-300"
              : isFailed ? "text-red-300"
              : "text-slate-400",
            ].join(" ")}
          >
            {meta.label}
          </span>
        </div>

        {/* Layer badge */}
        <span className="shrink-0 text-[9px] text-slate-600 font-mono">{meta.layer}</span>
      </div>

      {/* Running: show pulsing status */}
      {isRunning && (
        <p className="mt-1 text-[10px] text-blue-400/80">Processing…</p>
      )}

      {/* Completed: latency + hash */}
      {isCompleted && (
        <div className="mt-1 flex items-center gap-3 text-[10px] text-slate-500">
          {node.latencyMs !== undefined && (
            <span className="flex items-center gap-0.5">
              <Clock className="h-2.5 w-2.5" />
              {node.latencyMs < 1000
                ? `${node.latencyMs}ms`
                : `${(node.latencyMs / 1000).toFixed(1)}s`}
            </span>
          )}
          {node.stateSha256 && (
            <span className="flex items-center gap-0.5 font-mono">
              <Hash className="h-2.5 w-2.5" />
              {node.stateSha256.slice(0, 8)}
            </span>
          )}
        </div>
      )}

      {/* Failed: error message */}
      {isFailed && node.errorMessage && (
        <p className="mt-1 text-[10px] text-red-400/80 truncate">{node.errorMessage}</p>
      )}
    </button>
  );
}
```

### 9.6 `PipelineTimeline.tsx`

**`apps/ui/src/components/pipeline/PipelineTimeline.tsx`**

```tsx
"use client";
import { NodeCard } from "./NodeCard";
import type { NodeState } from "@/types/pipeline";
import { NODE_META } from "@/types/pipeline";

interface PipelineTimelineProps {
  nodes: NodeState[];
  selectedNodeId: string | null;
  onSelectNode: (id: string) => void;
}

export function PipelineTimeline({
  nodes,
  selectedNodeId,
  onSelectNode,
}: PipelineTimelineProps) {
  const completedCount = nodes.filter((n) => n.status === "completed").length;
  const totalCount = nodes.length;
  const pct = Math.round((completedCount / totalCount) * 100);

  return (
    <aside className="w-64 shrink-0 flex flex-col border-r border-slate-700/50 bg-slate-900/60 overflow-hidden">
      {/* Header */}
      <div className="border-b border-slate-700/50 px-4 py-3">
        <h2 className="text-xs font-semibold text-slate-300">Pipeline Timeline</h2>
        <div className="mt-2">
          <div className="flex items-center justify-between text-[10px] text-slate-500 mb-1">
            <span>{completedCount} / {totalCount} nodes</span>
            <span>{pct}%</span>
          </div>
          <div className="h-1 rounded-full bg-slate-700">
            <div
              className="h-1 rounded-full bg-indigo-500 transition-all duration-500"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Node list */}
      <div className="flex-1 overflow-y-auto p-3 space-y-1.5">
        {nodes.map((node) => {
          const meta = NODE_META.find((m) => m.id === node.id)!;
          return (
            <NodeCard
              key={node.id}
              node={node}
              meta={meta}
              isSelected={selectedNodeId === node.id}
              onSelect={() => onSelectNode(node.id)}
            />
          );
        })}
      </div>
    </aside>
  );
}
```

### 9.7 `StreamLog.tsx`

**`apps/ui/src/components/pipeline/StreamLog.tsx`**

Terminal-style scrolling log of trace events.

```tsx
"use client";
import { useEffect, useRef } from "react";
import type { TraceEvent } from "@/types/pipeline";

interface StreamLogProps {
  events: TraceEvent[];
}

function formatEvent(ev: TraceEvent): { prefix: string; text: string; color: string } {
  const ts = ev.ts ? new Date(ev.ts).toLocaleTimeString() : "—";
  switch (ev.type) {
    case "step_started":
      return { prefix: ts, text: `▶ ${ev.step_name} started`, color: "text-blue-400" };
    case "step_completed":
      return { prefix: ts, text: `✓ ${ev.step_name} completed`, color: "text-emerald-400" };
    case "step_failed":
      return { prefix: ts, text: `✗ ${ev.step_name} failed — ${ev.error_message}`, color: "text-red-400" };
    case "run_completed":
      return { prefix: ts, text: `✔ Run complete`, color: "text-emerald-300" };
    case "run_failed":
      return { prefix: ts, text: `✘ Run failed`, color: "text-red-300" };
    default:
      return {
        prefix: ts,
        text: JSON.stringify({ type: ev.type, ...Object.fromEntries(
          Object.entries(ev).filter(([k]) => !["type","ts","run_id"].includes(k))
        )}),
        color: "text-slate-500",
      };
  }
}

export function StreamLog({ events }: StreamLogProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events]);

  if (events.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-slate-600 text-xs font-mono">
        Waiting for trace events…
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-4 font-mono text-xs space-y-0.5">
      {events.map((ev, i) => {
        const { prefix, text, color } = formatEvent(ev);
        return (
          <div key={i} className="flex gap-3">
            <span className="text-slate-600 shrink-0 select-none">{prefix}</span>
            <span className={color}>{text}</span>
          </div>
        );
      })}
      <div ref={bottomRef} />
    </div>
  );
}
```

### 9.8 `NodeConsole.tsx`

**`apps/ui/src/components/pipeline/NodeConsole.tsx`**

Historical snapshot below: includes the old Prompt Hash tab that is no longer present in current code.

Center panel: 4 tabs (Stream / JSON State / Metadata / Prompt hash).

```tsx
"use client";
import { useState } from "react";
import { Terminal, Braces, Info, Key, Loader2, AlertCircle } from "lucide-react";
import { StreamLog } from "./StreamLog";
import type { TraceEvent } from "@/types/pipeline";
import type { NodeState } from "@/types/pipeline";

interface NodeConsoleProps {
  selectedNode: NodeState | null;
  selectedNodeLabel: string;
  activeModel: string | null;
  events: TraceEvent[];
  debugState: {
    loading: boolean;
    data: Record<string, unknown> | null;
    error: string | null;
    nodeId: string | null;
  };
  isConnected: boolean;
}

type ConsoleTab = "stream" | "json" | "metadata" | "prompt";

const TABS: { id: ConsoleTab; label: string; Icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "stream",   label: "Live Stream",    Icon: Terminal },
  { id: "json",     label: "Checkpoint JSON",Icon: Braces },
  { id: "metadata", label: "Metadata",       Icon: Info },
  { id: "prompt",   label: "Prompt Hash",    Icon: Key },
];

export function NodeConsole({
  selectedNode,
  selectedNodeLabel,
  activeModel,
  events,
  debugState,
  isConnected,
}: NodeConsoleProps) {
  const [tab, setTab] = useState<ConsoleTab>("stream");

  return (
    <div className="flex-1 flex flex-col min-w-0 bg-slate-950">
      {/* Console header */}
      <div className="border-b border-slate-700/50 px-4 py-2.5 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          {/* Live indicator */}
          <span className="flex items-center gap-1.5">
            <span
              className={[
                "inline-block h-2 w-2 rounded-full",
                isConnected ? "bg-emerald-400 animate-pulse" : "bg-slate-600",
              ].join(" ")}
            />
            <span className="text-[10px] font-semibold text-slate-500">
              {isConnected ? "LIVE" : "DISCONNECTED"}
            </span>
          </span>

          {selectedNode && (
            <>
              <span className="text-slate-700">·</span>
              <span className="text-xs font-medium text-slate-300">{selectedNodeLabel}</span>
            </>
          )}

          {activeModel && (
            <span className="rounded-md bg-indigo-900/40 px-2 py-0.5 text-[10px] text-indigo-300 border border-indigo-800/40">
              {activeModel}
            </span>
          )}
        </div>

        {selectedNode && (
          <span
            className={[
              "text-[10px] px-2 py-0.5 rounded border",
              selectedNode.status === "running"
                ? "text-blue-400 border-blue-700/40 bg-blue-900/20"
                : selectedNode.status === "completed"
                ? "text-emerald-400 border-emerald-700/40 bg-emerald-900/20"
                : "text-slate-500 border-slate-700 bg-slate-800/40",
            ].join(" ")}
          >
            {selectedNode.status.toUpperCase()}
          </span>
        )}
      </div>

      {/* Tab bar */}
      <div className="flex border-b border-slate-700/50 shrink-0">
        {TABS.map(({ id, label, Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={[
              "flex items-center gap-1.5 px-4 py-2 text-xs font-medium transition-colors border-b-2",
              tab === id
                ? "border-indigo-500 text-indigo-300"
                : "border-transparent text-slate-500 hover:text-slate-300",
            ].join(" ")}
          >
            <Icon className="h-3 w-3" />
            {label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-hidden">
        {tab === "stream" && <StreamLog events={events} />}

        {tab === "json" && (
          <div className="h-full overflow-y-auto p-4">
            {debugState.loading && (
              <div className="flex items-center gap-2 text-slate-500 text-xs">
                <Loader2 className="h-4 w-4 animate-spin" /> Loading checkpoint state…
              </div>
            )}
            {debugState.error && (
              <div className="flex items-center gap-2 text-slate-500 text-xs">
                <AlertCircle className="h-4 w-4" />
                {debugState.error}
              </div>
            )}
            {!debugState.loading && !debugState.error && debugState.data && (
              <pre className="text-[11px] text-slate-300 font-mono leading-relaxed whitespace-pre-wrap break-words">
                {JSON.stringify(debugState.data.state ?? debugState.data, null, 2)}
              </pre>
            )}
            {!debugState.loading && !debugState.error && !debugState.data && (
              <p className="text-xs text-slate-600">
                Select a completed node from the timeline to inspect its checkpoint state.
              </p>
            )}
          </div>
        )}

        {tab === "metadata" && (
          <div className="h-full overflow-y-auto p-4 space-y-3">
            {debugState.data ? (
              (() => {
                const s = debugState.data.state as Record<string, unknown> | undefined;
                const pins = (s?.pins as Record<string, unknown>) ?? {};
                const cp = s?.context_pack as Record<string, unknown> | undefined;
                return (
                  <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
                    {[
                      ["Model",        pins.model_id],
                      ["Seed",         pins.seed],
                      ["Temperature",  pins.temperature],
                      ["Domain",       cp?.domain],
                      ["Confidence",   cp?.domain_confidence != null
                        ? `${Math.round((cp.domain_confidence as number) * 100)}%`
                        : undefined],
                      ["RAG Hits",     (cp?.rag_hits as Record<string,unknown>)?.count],
                      ["Workflow ver", pins.workflow_version?.toString().slice(0, 12)],
                      ["Prompts ver",  pins.prompts_version?.toString().slice(0, 12)],
                      ["Checkpoint",   debugState.data.idx],
                      ["Created",      debugState.data.created_at
                        ? new Date(debugState.data.created_at as string).toLocaleString()
                        : undefined],
                    ]
                      .filter(([, v]) => v !== undefined && v !== null)
                      .map(([label, value]) => (
                        <>
                          <dt key={`dt-${label}`} className="text-slate-500">{label as string}</dt>
                          <dd key={`dd-${label}`} className="text-slate-200 font-mono">{String(value)}</dd>
                        </>
                      ))}
                  </dl>
                );
              })()
            ) : (
              <p className="text-xs text-slate-600">
                Select a completed node to view its metadata.
              </p>
            )}
          </div>
        )}

        {tab === "prompt" && (
          <div className="h-full overflow-y-auto p-4">
            {debugState.data ? (
              (() => {
                const s = debugState.data.state as Record<string, unknown> | undefined;
                const pins = (s?.pins as Record<string, unknown>) ?? {};
                return (
                  <div className="space-y-3">
                    <p className="text-xs text-slate-500">
                      Full prompt content is not exposed. Version hashes confirm prompt integrity.
                    </p>
                    <dl className="space-y-2 text-xs font-mono">
                      {pins.prompts_version && (
                        <>
                          <dt className="text-slate-500 text-[10px] uppercase tracking-wider">Prompt version hash</dt>
                          <dd className="text-indigo-300 break-all">{String(pins.prompts_version)}</dd>
                        </>
                      )}
                      {pins.workflow_version && (
                        <>
                          <dt className="text-slate-500 text-[10px] uppercase tracking-wider mt-3">Workflow graph hash</dt>
                          <dd className="text-indigo-300 break-all">{String(pins.workflow_version)}</dd>
                        </>
                      )}
                      {pins.rules_version && (
                        <>
                          <dt className="text-slate-500 text-[10px] uppercase tracking-wider mt-3">Rules hash</dt>
                          <dd className="text-indigo-300 break-all">{String(pins.rules_version)}</dd>
                        </>
                      )}
                    </dl>
                  </div>
                );
              })()
            ) : (
              <p className="text-xs text-slate-600">
                Select a completed node to view prompt version info.
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
```

### 9.9 `RunIntelligence.tsx`

**`apps/ui/src/components/pipeline/RunIntelligence.tsx`**

Right panel: domain, RAG, quality, iteration, controls.

```tsx
"use client";
import { Brain, Search, CheckCircle2, RefreshCw, XCircle, Download } from "lucide-react";
import type { RunMeta } from "@/types/blueprint";
import type { CheckpointSummary } from "@/types/pipeline";

interface QualitySnapshot {
  avgInvest: number;
  avgIso: number;
  globalScore: number | null;
  status: "pass" | "warn" | "fail" | null;
  iteration: number;
  gapReason: string | null;
}

interface RunIntelligenceProps {
  meta: RunMeta | null;
  latestCheckpoint: CheckpointSummary | null;
  quality: QualitySnapshot | null;
  runId: string;
  apiBase: string;
  onAbort?: () => void;
}

function StatBox({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-700/50 bg-slate-800/40 p-3">
      <p className="text-[9px] font-semibold uppercase tracking-widest text-slate-500 mb-1.5">
        {label}
      </p>
      {children}
    </div>
  );
}

function Bar({ value, max, color }: { value: number; max: number; color: string }) {
  const pct = Math.min(100, Math.round((value / max) * 100));
  return (
    <div className="h-1.5 rounded-full bg-slate-700 mt-1">
      <div className={`h-1.5 rounded-full transition-all duration-700 ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function RunIntelligence({
  meta,
  latestCheckpoint,
  quality,
  runId,
  apiBase,
  onAbort,
}: RunIntelligenceProps) {
  const globalPct = quality?.globalScore != null
    ? Math.round(quality.globalScore * 100)
    : null;

  const qualityColor =
    quality?.status === "pass" ? "bg-emerald-500" :
    quality?.status === "warn" ? "bg-yellow-500" : "bg-red-500";

  return (
    <aside className="w-56 shrink-0 flex flex-col border-l border-slate-700/50 bg-slate-900/60 overflow-y-auto">
      <div className="border-b border-slate-700/50 px-3 py-3">
        <h2 className="text-xs font-semibold text-slate-300">Run Intelligence</h2>
      </div>

      <div className="flex-1 p-3 space-y-2.5">

        {/* Domain */}
        <StatBox label="Domain">
          {meta?.domain ? (
            <div className="flex items-center gap-2">
              <Brain className="h-3.5 w-3.5 text-indigo-400" />
              <span className="text-sm font-semibold text-slate-200">{meta.domain}</span>
            </div>
          ) : (
            <span className="text-xs text-slate-500">Detecting…</span>
          )}
        </StatBox>

        {/* RAG */}
        <StatBox label="RAG Context">
          <div className="flex items-center gap-2">
            <Search className="h-3.5 w-3.5 text-cyan-400" />
            <span className="text-lg font-bold text-slate-200">
              {meta?.stats_json
                ? (meta.stats_json as Record<string,unknown>).rag_hits ?? "—"
                : "—"}
            </span>
          </div>
          <p className="text-[10px] text-slate-500 mt-0.5">hits found</p>
        </StatBox>

        {/* Quality */}
        <StatBox label="Quality Score">
          {globalPct !== null ? (
            <>
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold text-slate-200">{globalPct}%</span>
                <span
                  className={[
                    "text-[10px] px-1.5 py-0.5 rounded border",
                    quality?.status === "pass"
                      ? "text-emerald-400 border-emerald-700/40 bg-emerald-900/20"
                      : quality?.status === "warn"
                      ? "text-yellow-400 border-yellow-700/40 bg-yellow-900/20"
                      : "text-red-400 border-red-700/40 bg-red-900/20",
                  ].join(" ")}
                >
                  {quality?.status?.toUpperCase()}
                </span>
              </div>
              {quality && (
                <div className="mt-2 space-y-1.5">
                  <div>
                    <div className="flex justify-between text-[10px] text-slate-500">
                      <span>INVEST</span>
                      <span>{quality.avgInvest.toFixed(1)} / 6.0</span>
                    </div>
                    <Bar value={quality.avgInvest} max={6} color="bg-blue-500" />
                  </div>
                  <div>
                    <div className="flex justify-between text-[10px] text-slate-500">
                      <span>ISO</span>
                      <span>{quality.avgIso.toFixed(1)} / 5.0</span>
                    </div>
                    <Bar value={quality.avgIso} max={5} color="bg-purple-500" />
                  </div>
                </div>
              )}
            </>
          ) : (
            <span className="text-xs text-slate-500">Pending validation…</span>
          )}
        </StatBox>

        {/* Iteration */}
        {quality && quality.iteration > 0 && (
          <StatBox label="Iteration">
            <div className="flex items-center gap-2">
              <RefreshCw className="h-3.5 w-3.5 text-amber-400" />
              <span className="text-sm font-semibold text-slate-200">
                #{quality.iteration}
              </span>
            </div>
            {quality.gapReason && (
              <p className="mt-1 text-[10px] text-amber-300/70 italic leading-tight">
                "{quality.gapReason}"
              </p>
            )}
          </StatBox>
        )}

        {/* Checkpoint */}
        {latestCheckpoint && (
          <StatBox label="Last Checkpoint">
            <p className="text-xs font-medium text-slate-300">{latestCheckpoint.node_id}</p>
            <p className="text-[10px] font-mono text-slate-500 mt-0.5">
              #{latestCheckpoint.idx} · {latestCheckpoint.state_sha256.slice(0, 10)}…
            </p>
          </StatBox>
        )}
      </div>

      {/* Controls */}
      <div className="border-t border-slate-700/50 p-3 space-y-2">
        {meta?.status === "complete" && (
          <a
            href={`${apiBase}/maf/bundle/${runId}`}
            target="_blank"
            rel="noopener noreferrer"
            className="flex w-full items-center justify-center gap-2 rounded-md bg-emerald-600/20 border border-emerald-600/30 px-3 py-2 text-xs font-medium text-emerald-400 hover:bg-emerald-600/30 transition-colors"
          >
            <Download className="h-3 w-3" />
            Download Bundle
          </a>
        )}
        {meta?.status === "running" && onAbort && (
          <button
            onClick={onAbort}
            className="flex w-full items-center justify-center gap-2 rounded-md border border-red-700/30 px-3 py-2 text-xs font-medium text-red-400 hover:bg-red-900/20 transition-colors"
          >
            <XCircle className="h-3 w-3" />
            Abort Run
          </button>
        )}
        <p className="text-center font-mono text-[9px] text-slate-600 select-all break-all">
          {runId}
        </p>
      </div>
    </aside>
  );
}
```

### 9.10 `PipelineView.tsx`

**`apps/ui/src/components/pipeline/PipelineView.tsx`**

The 3-column container. Wires together all hooks and sub-components.

```tsx
"use client";
import { useState, useMemo } from "react";
import { PipelineTimeline } from "./PipelineTimeline";
import { NodeConsole } from "./NodeConsole";
import { RunIntelligence } from "./RunIntelligence";
import { usePipelineSSE } from "@/hooks/usePipelineSSE";
import { useRunStatus } from "@/hooks/useRunStatus";
import { useCheckpoints } from "@/hooks/useCheckpoints";
import { useNodeDebugState } from "@/hooks/useNodeDebugState";
import { NODE_META } from "@/types/pipeline";

interface PipelineViewProps {
  runId: string;
  apiBase: string;
}

export function PipelineView({ runId, apiBase }: PipelineViewProps) {
  const { meta, sessionId } = useRunStatus(runId, apiBase);
  const { nodes, events, isConnected, isDone } = usePipelineSSE(sessionId, apiBase);
  const checkpoints = useCheckpoints(runId, apiBase, !isDone);
  const debugState = useNodeDebugState(runId, apiBase);

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // When user selects a node with a checkpoint, fetch its state
  function handleSelectNode(id: string) {
    setSelectedNodeId(id);
    const hasCheckpoint = checkpoints.some((c) => c.node_id === id);
    if (hasCheckpoint) debugState.load(id);
  }

  const selectedNode = nodes.find((n) => n.id === selectedNodeId) ?? null;
  const selectedNodeLabel = selectedNode
    ? (NODE_META.find((m) => m.id === selectedNode.id)?.label ?? selectedNode.id)
    : "";

  // Latest completed checkpoint (for Run Intelligence)
  const latestCheckpoint = checkpoints.at(-1) ?? null;

  // Derive quality snapshot from latest checkpoint's state if available
  const quality = useMemo(() => {
    if (!debugState.data?.state) return null;
    const s = debugState.data.state as Record<string, unknown>;
    const qr = s.quality_report as Record<string, unknown> | undefined;
    const gs = qr?.global_summary as Record<string, unknown> | undefined;
    const lh = (s.loop_history as unknown[]) ?? [];
    const lastLoop = lh.at(-1) as Record<string, unknown> | undefined;
    if (!gs) return null;
    const invest = (gs.avg_invest as number) ?? 0;
    const iso = (gs.avg_iso as number) ?? 0;
    const globalScore = (invest + iso) / 11;
    return {
      avgInvest: invest,
      avgIso: iso,
      globalScore,
      status: (gs.status as "pass" | "warn" | "fail") ?? null,
      iteration: lh.length,
      gapReason: lastLoop?.reason as string | null ?? null,
    };
  }, [debugState.data]);

  return (
    <div className="flex h-screen flex-col bg-slate-950 text-slate-100">
      {/* Top bar */}
      <header className="flex items-center justify-between border-b border-slate-700/50 bg-slate-900/80 px-6 py-2.5 shrink-0">
        <div className="flex items-center gap-3">
          <span className="text-[10px] font-bold tracking-widest text-slate-500 uppercase">
            AIMARES
          </span>
          <span className="text-slate-700">·</span>
          <h1 className="text-sm font-semibold text-slate-100">Execution Pipeline</h1>
          <span className="flex items-center gap-1.5 rounded-full bg-blue-900/30 border border-blue-700/40 px-2.5 py-0.5 text-[10px] font-semibold text-blue-400">
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-blue-400 animate-pulse" />
            {isDone ? "Completed" : "Live"}
          </span>
        </div>
        {meta?.domain && (
          <span className="text-xs text-slate-400">
            {meta.domain}
            {meta.config_json?.model_id && (
              <span className="ml-2 text-slate-600">· {meta.config_json.model_id}</span>
            )}
          </span>
        )}
      </header>

      {/* 3-column body */}
      <div className="flex flex-1 overflow-hidden">
        <PipelineTimeline
          nodes={nodes}
          selectedNodeId={selectedNodeId}
          onSelectNode={handleSelectNode}
        />

        <NodeConsole
          selectedNode={selectedNode}
          selectedNodeLabel={selectedNodeLabel}
          activeModel={meta?.config_json?.model_id ?? null}
          events={events}
          debugState={debugState}
          isConnected={isConnected}
        />

        <RunIntelligence
          meta={meta}
          latestCheckpoint={latestCheckpoint}
          quality={quality}
          runId={runId}
          apiBase={apiBase}
        />
      </div>
    </div>
  );
}
```

---

## Wire into BlueprintClient

### 9.11 Update `ViewMode` type

Add `"pipeline"` to `ViewMode` in [apps/ui/src/types/blueprint.ts](../../apps/ui/src/types/blueprint.ts):

```ts
export type ViewMode = "blueprint" | "document" | "board" | "heatmap" | "pipeline";
```

### 9.12 Update `ViewModeToggle`

Add a 5th button to `MODES` in [apps/ui/src/components/blueprint/ViewModeToggle.tsx](../../apps/ui/src/components/blueprint/ViewModeToggle.tsx):

```ts
import { LayoutDashboard, FileText, Columns3, Grid3x3, Activity } from "lucide-react";

const MODES = [
  { id: "blueprint", label: "Blueprint", Icon: LayoutDashboard },
  { id: "document",  label: "Document",  Icon: FileText },
  { id: "board",     label: "Board",     Icon: Columns3 },
  { id: "heatmap",   label: "Heatmap",   Icon: Grid3x3 },
  { id: "pipeline",  label: "Live",      Icon: Activity },  // ← add
];
```

### 9.13 Auto-select `"pipeline"` when run is `running`

In `BlueprintClient.tsx`, override the URL-derived `viewMode` when status is running:

```ts
// After: const viewMode: ViewMode = isViewMode(rawView) ? rawView : "blueprint";
// Add:
const effectiveViewMode: ViewMode =
  data?.meta.status === "running" && !isViewMode(rawView)
    ? "pipeline"
    : viewMode;
```

### 9.14 Add pipeline branch to `BlueprintClient.tsx`

```tsx
{/* Pipeline mode: live execution view */}
{effectiveViewMode === "pipeline" && (
  <div className="flex-1 overflow-hidden">
    <PipelineView runId={runId} apiBase={apiBase} />
  </div>
)}
```

---

## File Summary

| File | Action |
|---|---|
| `apps/ui/src/types/pipeline.ts` | CREATE — all pipeline types and constants |
| `apps/ui/src/hooks/usePipelineSSE.ts` | CREATE — SSE trace → node states |
| `apps/ui/src/hooks/useRunStatus.ts` | CREATE — polling `GET /runs/{run_id}` |
| `apps/ui/src/hooks/useCheckpoints.ts` | CREATE — polling `GET /maf/checkpoints/{run_id}` |
| `apps/ui/src/hooks/useNodeDebugState.ts` | CREATE — on-demand checkpoint state |
| `apps/ui/src/components/pipeline/NodeCard.tsx` | CREATE |
| `apps/ui/src/components/pipeline/PipelineTimeline.tsx` | CREATE |
| `apps/ui/src/components/pipeline/StreamLog.tsx` | CREATE |
| `apps/ui/src/components/pipeline/NodeConsole.tsx` | CREATE |
| `apps/ui/src/components/pipeline/RunIntelligence.tsx` | CREATE |
| `apps/ui/src/components/pipeline/PipelineView.tsx` | CREATE |
| `apps/ui/src/types/blueprint.ts` | UPDATE — add `"pipeline"` to `ViewMode` |
| `apps/ui/src/components/blueprint/ViewModeToggle.tsx` | UPDATE — add 5th "Live" button |
| `apps/ui/src/app/run/[id]/BlueprintClient.tsx` | UPDATE — auto-select + render PipelineView |

---

## Data Flow Summary

```
/run/[id] loads
     │
     ├─ GET /runs/{run_id}         (3s poll)  → RunMeta (status, session_id, domain, config)
     │
     ├─ GET /trace/{session_id}/stream (SSE)  → step_started/completed/failed events
     │       drives NodeState[] in timeline
     │
     ├─ GET /maf/checkpoints/{run_id}  (3s)  → which nodes have persisted checkpoints
     │
     └─ GET /maf/debug/state/{run_id}/{node_id}  (on-demand, user click)
             → full RunState snapshot for JSON / Metadata / Prompt tabs
```

No backend changes needed — all endpoints are already live.
