// apps/ui/src/components/blueprint/ArtifactGrid.tsx
import type { ArtifactRef } from "@/types/blueprint";
import type { LucideIcon } from "lucide-react";
import { ArtifactCard } from "./ArtifactCard";
import { BundleDownload } from "./BundleDownload";
import { IntegrityBadge } from "./IntegrityBadge";
import { FileText, Database, Settings2, PackageOpen } from "lucide-react";
import { motion } from "framer-motion";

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

const GROUP_META: Record<GroupKey, { label: string; description: string; Icon: LucideIcon; color: string }> = {
  documents: {
    label: "Deliverable Documents",
    description: "Human-readable output files for stakeholders",
    Icon: FileText,
    color: "var(--accent)",
  },
  data: {
    label: "Structured Data (JSON)",
    description: "Machine-readable pipeline outputs for tooling",
    Icon: Database,
    color: "#10b981",
  },
  system: {
    label: "System & Trace Files",
    description: "Audit logs, checksums, RAG context, manifest",
    Icon: Settings2,
    color: "var(--text-4)",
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
    <div className="space-y-8 p-8 max-w-7xl mx-auto">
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

        const GroupIcon = meta.Icon;
        return (
          <section key={groupKey} className="space-y-4">
            {/* Group header */}
            <div className="flex items-center gap-2 border-b border-slate-800/60 pb-3">
              <GroupIcon className="w-4 h-4 shrink-0" style={{ color: meta.color }} />
              <h3 className="text-base font-semibold text-text-1">{meta.label}</h3>
              <span className="text-xs text-text-4 ml-1">{meta.description}</span>
            </div>

            {/* Cards grid */}
            <motion.div
              initial="hidden"
              animate="show"
              variants={{
                show: { transition: { staggerChildren: 0.05 } },
              }}
              className="grid gap-3 grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5"
            >
              {items.map((artifact) => (
                <motion.div
                  key={artifact.kind}
                  variants={{
                    hidden: { opacity: 0, scale: 0.95 },
                    show: { opacity: 1, scale: 1, transition: { type: "spring", stiffness: 300, damping: 24 } },
                  }}
                >
                  <ArtifactCard
                    artifact={artifact}
                    runId={runId}
                  />
                </motion.div>
              ))}
            </motion.div>
          </section>
        );
      })}

      {/* ─── Empty state ──────────────────────────────────────────── */}
      {totalCount === 0 && (
        <div className="flex flex-col items-center justify-center py-20 text-text-5">
          <PackageOpen className="w-10 h-10 mb-3 text-text-5" />
          <p className="text-base font-medium text-text-4">No artifacts available</p>
          <p className="text-sm mt-1 text-text-5">Artifacts are generated when the pipeline completes successfully.</p>
        </div>
      )}
    </div>
  );
}
