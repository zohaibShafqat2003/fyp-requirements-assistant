import type { ArtifactRef } from "@/types/blueprint";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";
import { motion } from "framer-motion";
import { 
  FileText, Layout, Plug, Palette, Search, ShieldCheck, Database, GitMerge, Package, Download 
} from "lucide-react";

interface Props {
  artifact: ArtifactRef;
  runId: string;
  apiBase: string;
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

const KIND_META: Record<string, { icon: React.ReactNode; label: string; colorClass: string }> = {
  srs_md:              { icon: <FileText className="w-5 h-5" />, label: "SRS Document", colorClass: "text-blue-400" },
  srs_docx:            { icon: <FileText className="w-5 h-5" />, label: "SRS (Word)", colorClass: "text-blue-400" },
  srs_pdf:             { icon: <FileText className="w-5 h-5" />, label: "SRS (PDF)", colorClass: "text-blue-400" },
  stories_md:          { icon: <Layout className="w-5 h-5" />, label: "User Stories (MD)", colorClass: "text-blue-400" },
  stories_docx:        { icon: <Layout className="w-5 h-5" />, label: "User Stories (Word)", colorClass: "text-blue-400" },
  stories_pdf:         { icon: <Layout className="w-5 h-5" />, label: "User Stories (PDF)", colorClass: "text-blue-400" },
  stories_json:        { icon: <Database className="w-5 h-5" />, label: "User Stories (JSON)", colorClass: "text-emerald-400" },
  api_spec_md:         { icon: <Plug className="w-5 h-5" />, label: "API Specification", colorClass: "text-blue-400" },
  api_spec_docx:       { icon: <Plug className="w-5 h-5" />, label: "API Spec (Word)", colorClass: "text-blue-400" },
  api_spec_pdf:        { icon: <Plug className="w-5 h-5" />, label: "API Spec (PDF)", colorClass: "text-blue-400" },
  uiux_spec_md:        { icon: <Palette className="w-5 h-5" />, label: "UI/UX Spec", colorClass: "text-blue-400" },
  uiux_spec_docx:      { icon: <Palette className="w-5 h-5" />, label: "UI/UX Spec (Word)", colorClass: "text-blue-400" },
  uiux_spec_pdf:       { icon: <Palette className="w-5 h-5" />, label: "UI/UX Spec (PDF)", colorClass: "text-blue-400" },
  uiux_pack_json:      { icon: <Database className="w-5 h-5" />, label: "UI/UX Pack (JSON)", colorClass: "text-emerald-400" },
  devplan_spec_md:     { icon: <FileText className="w-5 h-5" />, label: "Dev Plan (MD)", colorClass: "text-blue-400" },
  devplan_spec_docx:   { icon: <FileText className="w-5 h-5" />, label: "Dev Plan (Word)", colorClass: "text-blue-400" },
  devplan_spec_pdf:    { icon: <FileText className="w-5 h-5" />, label: "Dev Plan (PDF)", colorClass: "text-blue-400" },
  leaddev_engineering_spec: { icon: <FileText className="w-5 h-5" />, label: "LeadDev Engineering Spec (MD)", colorClass: "text-blue-400" },
  leaddev_engineering_spec_md: { icon: <FileText className="w-5 h-5" />, label: "LeadDev Engineering Spec (MD)", colorClass: "text-blue-400" },
  leaddev_engineering_spec_docx: { icon: <FileText className="w-5 h-5" />, label: "LeadDev Engineering Spec (Word)", colorClass: "text-blue-400" },
  leaddev_engineering_spec_pdf: { icon: <FileText className="w-5 h-5" />, label: "LeadDev Engineering Spec (PDF)", colorClass: "text-blue-400" },
  dev_plan_json:       { icon: <Database className="w-5 h-5" />, label: "Dev Plan (JSON)", colorClass: "text-emerald-400" },
  gap_report_md:       { icon: <Search className="w-5 h-5" />, label: "Gap Report (MD)", colorClass: "text-blue-400" },
  gap_report_json:     { icon: <Database className="w-5 h-5" />, label: "Gap Report (JSON)", colorClass: "text-emerald-400" },
  quality_report_json: { icon: <ShieldCheck className="w-5 h-5" />, label: "Quality Report", colorClass: "text-emerald-400" },
  traceability_csv:    { icon: <GitMerge className="w-5 h-5" />, label: "Traceability Matrix", colorClass: "text-blue-400" },
  context_pack_json:   { icon: <Database className="w-5 h-5" />, label: "Context Pack", colorClass: "text-zinc-400" },
  domain_pack_json:    { icon: <Database className="w-5 h-5" />, label: "Domain Pack", colorClass: "text-zinc-400" },
  brief_json:          { icon: <FileText className="w-5 h-5" />, label: "Brief", colorClass: "text-zinc-400" },
  agent_kit_json:      { icon: <Database className="w-5 h-5" />, label: "Agent Kit", colorClass: "text-zinc-400" },
  rag_hits_json:       { icon: <Search className="w-5 h-5" />, label: "RAG Hits", colorClass: "text-zinc-400" },
  rag_by_step_json:    { icon: <Search className="w-5 h-5" />, label: "RAG By Step", colorClass: "text-zinc-400" },
  trace_jsonl:         { icon: <GitMerge className="w-5 h-5" />, label: "Trace Log", colorClass: "text-zinc-400" },
  manifest_json:       { icon: <FileText className="w-5 h-5" />, label: "Manifest", colorClass: "text-zinc-400" },
  checksums_txt:       { icon: <ShieldCheck className="w-5 h-5" />, label: "Checksums", colorClass: "text-zinc-400" },
  bundle_zip:          { icon: <Package className="w-5 h-5" />, label: "Bundle ZIP", colorClass: "text-blue-400" },
};

export function buildArtifactHref(apiBase: string, runId: string, artifact: ArtifactRef): string {
  return (
    artifact.url ??
    withApiBase(apiBase, API_ROUTES.maf.artifact(runId, artifact.filename))
  );
}

export function ArtifactCard({ artifact, runId, apiBase }: Props) {
  const meta = KIND_META[artifact.kind] ?? { icon: <FileText className="w-5 h-5" />, label: artifact.filename, colorClass: "text-zinc-400" };
  const sha = artifact.sha256 ? artifact.sha256.slice(0, 8) : null;
  const href = buildArtifactHref(apiBase, runId, artifact);

  return (
    <motion.div
      whileHover={{ y: -4, scale: 1.02, transition: { duration: 0.2 } }}
      className="flex flex-col gap-3 rounded-xl border border-white/5 bg-zinc-900/40 p-5 shadow-sm hover:shadow-lg hover:border-blue-500/40 hover:bg-zinc-800/60 transition-colors h-full"
    >
      {/* Icon + Label */}
      <div className="flex items-start gap-3">
        <div className={`shrink-0 p-1.5 rounded-lg border border-white/5 bg-zinc-950/40 shadow-inner ${meta.colorClass}`}>
          {meta.icon}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-[13px] font-bold text-zinc-200 tracking-tight leading-snug">{meta.label}</p>
        </div>
      </div>

      {/* Filename */}
      <p
        className="text-[11px] font-mono font-medium text-zinc-500 truncate"
        title={artifact.filename}
      >
        {artifact.filename}
      </p>

      {/* Size + SHA */}
      <div className="flex justify-between items-center mt-1">
        <span className="text-[10px] font-black uppercase tracking-widest text-zinc-600 bg-zinc-950/40 px-2 py-0.5 rounded-md border border-white/5">{formatBytes(artifact.size_bytes)}</span>
        {sha && (
          <span
            className="text-[10px] font-mono font-bold uppercase tracking-widest text-zinc-500"
            title={artifact.sha256}
          >
            SHA:{sha}
          </span>
        )}
      </div>

      {/* Download button */}
      <a
        href={href}
        download={artifact.filename}
        className="mt-auto flex items-center justify-center gap-2 rounded-lg bg-blue-500/10 hover:bg-blue-500/20 border border-blue-500/20 text-blue-400 text-[11px] font-black uppercase tracking-[0.2em] px-3 py-2 transition-colors shadow-sm"
      >
        <Download className="w-3.5 h-3.5" /> Fetch
      </a>
    </motion.div>
  );
}
