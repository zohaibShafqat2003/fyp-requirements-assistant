import type { ArtifactRef } from "@/types/blueprint";
import { motion } from "framer-motion";

interface Props {
  artifact: ArtifactRef;
  runId: string;
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

const KIND_META: Record<string, { icon: string; label: string }> = {
  srs_md:              { icon: "📄", label: "SRS Document" },
  stories_md:          { icon: "📝", label: "User Stories (MD)" },
  stories_json:        { icon: "📋", label: "User Stories (JSON)" },
  api_spec_md:         { icon: "🔌", label: "API Specification" },
  uiux_spec_md:        { icon: "🎨", label: "UI/UX Spec" },
  uiux_pack_json:      { icon: "🎨", label: "UI/UX Pack (JSON)" },
  devplan_spec_md:     { icon: "🧑‍💻", label: "Dev Plan (MD)" },
  dev_plan_json:       { icon: "🧑‍💻", label: "Dev Plan (JSON)" },
  gap_report_md:       { icon: "📊", label: "Gap Report (MD)" },
  gap_report_json:     { icon: "📊", label: "Gap Report (JSON)" },
  quality_report_json: { icon: "✅", label: "Quality Report" },
  traceability_csv:    { icon: "🔗", label: "Traceability Matrix" },
  context_pack_json:   { icon: "🧠", label: "Context Pack" },
  domain_pack_json:    { icon: "🏷️", label: "Domain Pack" },
  brief_json:          { icon: "📎", label: "Brief" },
  agent_kit_json:      { icon: "🤖", label: "Agent Kit" },
  rag_hits_json:       { icon: "🔍", label: "RAG Hits" },
  rag_by_step_json:    { icon: "🔍", label: "RAG By Step" },
  trace_jsonl:         { icon: "📡", label: "Trace Log" },
  manifest_json:       { icon: "📜", label: "Manifest" },
  checksums_txt:       { icon: "🔐", label: "Checksums" },
  bundle_zip:          { icon: "📦", label: "Bundle ZIP" },
};

export function ArtifactCard({ artifact, runId }: Props) {
  const meta = KIND_META[artifact.kind] ?? { icon: "📁", label: artifact.filename };
  const sha = artifact.sha256 ? artifact.sha256.slice(0, 8) : null;
  // Use pre-fetched signed URL; fall back to redirect endpoint
  const href = artifact.url ?? `/api/maf/artifacts/${runId}/${artifact.filename}`;

  return (
    <motion.div
      whileHover={{ y: -4, scale: 1.02, transition: { duration: 0.2 } }}
      className="flex flex-col gap-2 rounded-xl border border-slate-700/60 bg-slate-800/40 p-4 shadow-sm hover:shadow-lg hover:border-indigo-500/40 transition-colors"
    >
      {/* Icon + Label */}
      <div className="flex items-start gap-2">
        <span className="text-2xl leading-none">{meta.icon}</span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-slate-100 leading-snug">{meta.label}</p>
        </div>
      </div>

      {/* Filename */}
      <p
        className="text-xs font-mono text-slate-400 truncate"
        title={artifact.filename}
      >
        {artifact.filename}
      </p>

      {/* Size + SHA */}
      <div className="flex items-center gap-2 text-xs text-slate-500 flex-wrap">
        <span>{formatBytes(artifact.size_bytes)}</span>
        {sha && (
          <>
            <span className="text-slate-600">·</span>
            <span
              className="font-mono rounded bg-slate-900 px-1.5 py-0.5 text-slate-400"
              title={artifact.sha256}
            >
              sha:{sha}
            </span>
          </>
        )}
      </div>

      {/* Download button */}
      <a
        href={href}
        download={artifact.filename}
        className="mt-auto inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold px-3 py-1.5 transition-colors"
      >
        ⬇ Download
      </a>
    </motion.div>
  );
}
