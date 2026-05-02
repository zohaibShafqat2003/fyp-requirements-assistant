// apps/ui/src/components/blueprint/ArtifactGrid.tsx
import type { ComponentType } from "react";

import type { ArtifactRef } from "@/types/blueprint";
import { ArtifactCard } from "./ArtifactCard";
import { BundleDownload } from "./BundleDownload";
import { IntegrityBadge } from "./IntegrityBadge";
import { FileText, Database, Settings2, PackageOpen } from "lucide-react";
import { motion } from "framer-motion";

type GroupKey = "documents" | "data" | "system";

// Grouping — maps each kind to a display group
const GROUP_MAP: Record<string, GroupKey> = {
  srs_md:              "documents",
  srs_docx:            "documents",
  srs_pdf:             "documents",
  stories_md:          "documents",
  stories_docx:        "documents",
  stories_pdf:         "documents",
  api_spec_md:         "documents",
  api_spec_docx:       "documents",
  api_spec_pdf:        "documents",
  uiux_spec_md:        "documents",
  uiux_spec_docx:      "documents",
  uiux_spec_pdf:       "documents",
  devplan_spec_md:     "documents",
  devplan_spec_docx:   "documents",
  devplan_spec_pdf:    "documents",
  leaddev_engineering_spec: "documents",
  leaddev_engineering_spec_md: "documents",
  leaddev_engineering_spec_docx: "documents",
  leaddev_engineering_spec_pdf: "documents",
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

type GroupIconProps = {
  className?: string;
};

const GROUP_META: Record<GroupKey, { label: string; description: string; Icon: ComponentType<GroupIconProps>; colorClass: string }> = {
  documents: {
    label: "Deliverables",
    description: "Human-readable output files",
    Icon: FileText,
    colorClass: "text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.6)]",
  },
  data: {
    label: "Core Data",
    description: "Machine-readable artifacts",
    Icon: Database,
    colorClass: "text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.5)]",
  },
  system: {
    label: "System Data",
    description: "Audit logs, manifests & state",
    Icon: Settings2,
    colorClass: "text-zinc-400",
  },
};

interface Props {
  artifacts: ArtifactRef[];
  runId: string;
  apiBase: string;
}

export function ArtifactGrid({ artifacts, runId, apiBase }: Props) {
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
    <div className="space-y-6 sm:space-y-8 px-4 sm:px-6 lg:px-8 py-6 sm:py-8 max-w-7xl mx-auto">
      {/* ─── Header ─────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <h2 className="text-[16px] font-black text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400 tracking-tight drop-shadow-sm">Generated Artifacts</h2>
          <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-zinc-500">
            {totalCount} file{totalCount !== 1 ? "s" : ""} securely traced
          </p>
        </div>
        <IntegrityBadge artifacts={artifacts} />
      </div>

      {/* ─── Bundle Download CTA ───────────────────────────────────── */}
      <BundleDownload runId={runId} apiBase={apiBase} bundleArtifact={bundleArtifact} />
      {displayArtifacts.length > 0 && displayArtifacts.every((artifact) => !artifact.url) && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-[11px] font-semibold text-amber-300">
          Artifact metadata loaded, but no downloadable URLs returned.
        </div>
      )}

      {/* ─── Artifact Groups ──────────────────────────────────────── */}
      {(["documents", "data", "system"] as const).map((groupKey) => {
        const items = groups[groupKey];
        if (items.length === 0) return null;
        const meta = GROUP_META[groupKey];

        const GroupIcon = meta.Icon;
        return (
          <section key={groupKey} className="space-y-4">
            {/* Group header */}
            <div className="flex items-center gap-2.5 border-b border-white/5 pb-3">
              <GroupIcon className={`w-4 h-4 shrink-0 ${meta.colorClass}`} />
              <h3 className="text-[12px] font-black uppercase tracking-[0.2em] text-zinc-300">{meta.label}</h3>
              <span className="text-[12px] font-medium text-zinc-600 truncate">— {meta.description}</span>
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
                    apiBase={apiBase}
                  />
                </motion.div>
              ))}
            </motion.div>
          </section>
        );
      })}

      {/* ─── Empty state ──────────────────────────────────────────── */}
      {totalCount === 0 && (
        <div className="flex flex-col items-center justify-center py-12 rounded-xl border-2 border-dashed border-white/5 bg-zinc-900/20">
          <PackageOpen className="w-8 h-8 mb-3 text-zinc-700" />
          <p className="text-[12px] font-black uppercase tracking-widest text-zinc-500">No output packages generated</p>
        </div>
      )}
    </div>
  );
}
