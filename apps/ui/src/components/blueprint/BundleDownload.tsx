import type { ArtifactRef } from "@/types/blueprint";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";
import { PackageOpen, DownloadCloud } from "lucide-react";

interface Props {
  runId: string;
  apiBase: string;
  bundleArtifact?: ArtifactRef | null;
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

export function buildBundleHref(
  apiBase: string,
  runId: string,
  bundleArtifact?: ArtifactRef | null
): string {
  return bundleArtifact?.url ?? withApiBase(apiBase, API_ROUTES.maf.bundle(runId));
}

export function BundleDownload({ runId, apiBase, bundleArtifact }: Props) {
  // Use pre-fetched signed URL if available; fall back to server-side redirect
  const href = buildBundleHref(apiBase, runId, bundleArtifact);
  const sizeLabel = bundleArtifact?.size_bytes
    ? ` · ${formatBytes(bundleArtifact.size_bytes)}`
    : "";

  return (
    <div className="rounded-2xl border border-blue-500/30 bg-zinc-950/60 backdrop-blur-xl p-6 md:p-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-6 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.05),0_0_30px_rgba(37,99,235,0.1)] relative overflow-hidden group hover:border-blue-500/50 transition-colors">
      <div className="absolute inset-0 bg-blue-500/5 translate-y-full group-hover:translate-y-0 transition-transform duration-500 ease-out" />
      
      <div className="flex items-start md:items-center gap-5 relative z-10">
        <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/20 shadow-[0_0_15px_rgba(59,130,246,0.3)] shrink-0">
          <PackageOpen className="w-8 h-8 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.6)]" />
        </div>
        <div>
          <p className="text-[18px] font-black text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-300 tracking-tight">Complete Payload Archive</p>
          <div className="flex items-center gap-2 mt-1 flex-wrap">
            <p className="text-[12px] font-black uppercase tracking-[0.2em] text-blue-500/70">
              {bundleArtifact ? "22" : "ALL"} Artifacts {sizeLabel}
            </p>
            <span className="text-zinc-700">•</span>
            <p className="text-[11px] font-mono font-medium text-zinc-500">bundle.zip</p>
          </div>
        </div>
      </div>
      
      <a
        href={href}
        download="bundle.zip"
        className="relative z-10 w-full md:w-auto shrink-0 inline-flex items-center justify-center gap-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-black uppercase tracking-widest text-[12px] px-8 py-3.5 shadow-[0_0_15px_rgba(37,99,235,0.4)] transition-all transform hover:scale-105"
      >
        <DownloadCloud className="w-4 h-4" /> Download All
      </a>
    </div>
  );
}
