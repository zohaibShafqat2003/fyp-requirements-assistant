// apps/ui/src/components/blueprint/TraceDetailDrawer.tsx
"use client";

import type { TraceNodeData } from "@/types/traceability";

interface Props {
  node: TraceNodeData;
  onClose: () => void;
}

// ── Small helpers ─────────────────────────────────────────────────────────────

function Field({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
        {label}
      </span>
      <span className="text-sm text-slate-200 break-words">{value}</span>
    </div>
  );
}

function ListField({
  label,
  items,
  numbered = false,
  mono = false,
}: {
  label: string;
  items: string[];
  numbered?: boolean;
  mono?: boolean;
}) {
  if (!items.length) return null;
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
        {label}
      </span>
      <ul className="space-y-1">
        {items.map((item, i) => (
          <li key={i} className="flex gap-1.5 text-sm text-slate-300 leading-snug">
            <span className={`shrink-0 mt-0.5 ${numbered ? "text-slate-500 text-xs" : "text-slate-600"}`}>
              {numbered ? `${i + 1}.` : "•"}
            </span>
            <span className={mono ? "font-mono text-xs break-all text-slate-200" : ""}>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function KvTable({ label, obj }: { label: string; obj: Record<string, string> }) {
  const entries = Object.entries(obj);
  if (!entries.length) return null;
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</span>
      <div className="rounded bg-slate-800/60 px-2 py-1.5 space-y-1">
        {entries.map(([k, v]) => (
          <div key={k} className="flex gap-2 text-xs font-mono">
            <span className="text-amber-300 shrink-0">{k}</span>
            <span className="text-slate-400">{v}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Per-type body ─────────────────────────────────────────────────────────────

function NodeBody({ node }: { node: TraceNodeData }) {
  switch (node.nodeType) {
    case "story":
      return (
        <div className="space-y-4">
          <div className="flex flex-col gap-0.5">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Story</span>
            <p className="text-sm text-slate-300 leading-relaxed italic">{node.storyText}</p>
          </div>
          <Field label="Persona" value={node.persona} />
          <Field label="Journey" value={node.journey} />
          <ListField label="Flow Steps" items={node.flow} numbered />
          <ListField label="Acceptance Criteria" items={node.acceptanceCriteria} />
        </div>
      );
    case "screen":
      return (
        <div className="space-y-4">
          <Field label="Purpose" value={node.purpose} />
          {node.journey && <Field label="Journey" value={node.journey} />}
          {node.permissions.length > 0 && (
            <div className="flex flex-col gap-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Permissions</span>
              <div className="flex flex-wrap gap-1">
                {node.permissions.map((p) => (
                  <span key={p} className="rounded bg-violet-900/60 border border-violet-700 text-violet-200 text-[10px] px-1.5 py-0.5">{p}</span>
                ))}
              </div>
            </div>
          )}
          <ListField label={`Components (${node.componentCount})`} items={node.components} mono />
        </div>
      );
    case "api":
      return (
        <div className="space-y-4">
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Endpoint</span>
            <code className="text-xs font-mono text-teal-300 break-all bg-teal-950/50 px-2 py-1 rounded">
              {node.label}
            </code>
          </div>
          <Field label="Purpose" value={node.purpose} />
          {node.resource && <Field label="Resource" value={node.resource} />}
          {node.authz.length > 0 && (
            <div className="flex flex-col gap-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Auth / Roles</span>
              <div className="flex flex-wrap gap-1">
                {node.authz.map((a) => (
                  <span key={a} className="rounded bg-teal-900/60 border border-teal-700 text-teal-200 text-[10px] px-1.5 py-0.5">{a}</span>
                ))}
              </div>
            </div>
          )}
          <KvTable label="Request Schema" obj={node.requestSchema} />
        </div>
      );
    case "datamodel":
      return (
        <div className="space-y-4">
          {node.keyFields.length > 0 && (
            <div className="flex flex-col gap-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Primary Keys</span>
              <div className="flex flex-wrap gap-1">
                {node.keyFields.map((k) => (
                  <span key={k} className="rounded bg-amber-900/60 border border-amber-700 text-amber-200 text-[10px] px-1.5 py-0.5 font-mono">{k}</span>
                ))}
              </div>
            </div>
          )}
          {node.fields.length > 0 && (
            <div className="flex flex-col gap-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Fields ({node.fieldCount})
              </span>
              <div className="rounded bg-slate-800/60 overflow-hidden">
                {node.fields.map((f, i) => (
                  <div key={f.name} className={`flex justify-between px-2 py-1 text-xs font-mono ${i % 2 === 0 ? "" : "bg-slate-800/40"}`}>
                    <span className="text-amber-200">{f.name}</span>
                    <span className="text-slate-500">{f.type}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      );
    case "nfr":
      return (
        <div className="space-y-4">
          <div className="flex flex-col gap-0.5">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Requirement</span>
            <p className="text-sm text-slate-300 leading-relaxed">{node.requirement}</p>
          </div>
          <ListField label={`Controls (${node.controlCount})`} items={node.controls} />
        </div>
      );
  }
}

// ── Badge config ──────────────────────────────────────────────────────────────

const TYPE_BADGE: Record<TraceNodeData["nodeType"], { text: string; cls: string }> = {
  story:     { text: "Story",      cls: "bg-indigo-500" },
  screen:    { text: "Screen",     cls: "bg-violet-500" },
  api:       { text: "API",        cls: "bg-teal-500" },
  datamodel: { text: "Data Model", cls: "bg-amber-500" },
  nfr:       { text: "NFR",        cls: "bg-rose-500" },
};

const NODE_TITLE: (node: TraceNodeData) => string = (node) => {
  switch (node.nodeType) {
    case "story":     return node.label;
    case "screen":    return node.label;
    case "api":       return node.label.split(" ").slice(1).join(" "); // path only
    case "datamodel": return node.label;
    case "nfr":       return node.label;
  }
};

// ── Drawer ────────────────────────────────────────────────────────────────────

export function TraceDetailDrawer({ node, onClose }: Props) {
  const badge = TYPE_BADGE[node.nodeType];

  return (
    <aside
      className="w-80 shrink-0 border-l border-slate-800 bg-slate-900 flex flex-col overflow-hidden"
      style={{ animation: "slideInRight 150ms ease-out" }}
    >
      <style>{`
        @keyframes slideInRight {
          from { transform: translateX(100%); opacity: 0; }
          to   { transform: translateX(0);    opacity: 1; }
        }
      `}</style>

      {/* Header */}
      <div className="flex items-start justify-between px-4 py-3 border-b border-slate-800 gap-2">
        <div className="flex flex-col gap-1 min-w-0">
          <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded self-start ${badge.cls} text-white`}>
            {badge.text}
          </span>
          <p className="text-sm font-semibold text-slate-100 break-words leading-snug">
            {NODE_TITLE(node)}
          </p>
        </div>
        <button
          onClick={onClose}
          className="shrink-0 mt-0.5 text-slate-500 hover:text-slate-200 hover:bg-slate-700 w-6 h-6 flex items-center justify-center rounded transition-colors text-sm"
          aria-label="Close detail drawer"
        >
          ✕
        </button>
      </div>

      {/* Scrollable body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-thin scrollbar-thumb-slate-700 scrollbar-track-transparent">
        <NodeBody node={node} />
      </div>
    </aside>
  );
}

