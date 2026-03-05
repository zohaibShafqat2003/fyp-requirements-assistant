// apps/ui/src/components/blueprint/ArtifactGrid.tsx
import type { ArtifactRef } from "@/types/blueprint";
import { ArtifactCard } from "./ArtifactCard";
import { BundleDownload } from "./BundleDownload";
import { IntegrityBadge } from "./IntegrityBadge";

type GroupKey = "documents" | "data" | "system";

// Grouping — maps each kind to a display group
const GROUP_MAP: Record<string, GroupKey> = {
  srs_md:              "documents",
  stories_md:          "documents",
  api_spec_md:         "documents",
  uiux_spec_md:        "documents",
  devplan_spec_md:     "documents",
  gap_report_md:       "documents",
  traceability_csv:    "documents",

  stories_json:        "data",
  quality_report_json: "data",
  gap_report_json:     "data",
  uiux_pack_json:      "data",
  dev_plan_json:       "data",
  context_pack_json:   "data",
  domain_pack_json:    "data",
  brief_json:          "data",

  agent_kit_json:      "system",
  rag_hits_json:       "system",
  rag_by_step_json:    "system",
  trace_jsonl:         "system",
  manifest_json:       "system",
  checksums_txt:       "system",
};

const GROUP_META: Record<GroupKey, { label: string; description: string }> = {
  documents: {
    label: "📄 Deliverable Documents",
    description: "Human-readable output files for stakeholders",
  },
  data: {
    label: "📋 Structured Data (JSON)",
    description: "Machine-readable pipeline outputs for tooling",
  },
  system: {
    label: "🔧 System & Trace Files",
    description: "Audit logs, checksums, RAG context, manifest",
  },
};

interface Props {
  artifacts: ArtifactRef[];
  runId: string;
}

export function ArtifactGrid({ artifacts, runId }: Props) {
  // Separate bundle.zip — it gets its own prominent CTA
  const bundleArtifact = artifacts.find((a) => a.kind === "bundle_zip") ?? null;
  const displayArtifacts = artifacts.filter((a) => a.kind !== "bundle_zip");

  // Group remaining artifacts
  const groups: Record<GroupKey, ArtifactRef[]> = {
    documents: [],
    data: [],
    system: [],
  };
  for (const a of displayArtifacts) {
    const g = GROUP_MAP[a.kind] ?? "system";
    groups[g].push(a);
  }

  const totalCount = artifacts.length;

  return (
    <div className="space-y-6 p-6">
      {/* ─── Header ─────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Generated Artifacts</h2>
          <p className="text-sm text-slate-400 mt-0.5">
            {totalCount} file{totalCount !== 1 ? "s" : ""} produced by the pipeline
          </p>
        </div>
        <IntegrityBadge artifacts={artifacts} />
      </div>

      {/* ─── Bundle Download CTA ───────────────────────────────────── */}
      <BundleDownload runId={runId} bundleArtifact={bundleArtifact} />

      {/* ─── Artifact Groups ──────────────────────────────────────── */}
      {(["documents", "data", "system"] as const).map((groupKey) => {
        const items = groups[groupKey];
        if (items.length === 0) return null;
        const meta = GROUP_META[groupKey];

        return (
          <section key={groupKey} className="space-y-3">
            {/* Group header */}
            <div className="border-b border-slate-700 pb-2">
              <h3 className="text-base font-semibold text-slate-200">{meta.label}</h3>
              <p className="text-xs text-slate-500">{meta.description}</p>
            </div>

            {/* Cards grid */}
            <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
              {items.map((artifact) => (
                <ArtifactCard
                  key={artifact.kind}
                  artifact={artifact}
                  runId={runId}
                />
              ))}
            </div>
          </section>
        );
      })}

      {/* ─── Empty state ──────────────────────────────────────────── */}
      {totalCount === 0 && (
        <div className="flex flex-col items-center justify-center py-20 text-slate-500">
          <span className="text-4xl mb-3">📭</span>
          <p className="text-base font-medium">No artifacts available</p>
          <p className="text-sm mt-1">Artifacts are generated when the pipeline completes successfully.</p>
        </div>
      )}
    </div>
  );
}
