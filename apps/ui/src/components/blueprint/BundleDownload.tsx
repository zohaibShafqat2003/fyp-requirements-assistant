// apps/ui/src/components/blueprint/BundleDownload.tsx
import type { ArtifactRef } from "@/types/blueprint";

interface Props {
  runId: string;
  bundleArtifact?: ArtifactRef | null;
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

export function BundleDownload({ runId, bundleArtifact }: Props) {
  // Use pre-fetched signed URL if available; fall back to server-side redirect
  const href = bundleArtifact?.url ?? `/api/maf/bundle/${runId}`;
  const sizeLabel = bundleArtifact?.size_bytes
    ? ` · ${formatBytes(bundleArtifact.size_bytes)}`
    : "";

  return (
    <div className="rounded-xl border-2 border-indigo-500/40 bg-indigo-500/10 p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <span className="text-3xl leading-none">📦</span>
        <div>
          <p className="text-base font-bold text-slate-100">Complete Bundle</p>
          <p className="text-sm text-slate-400">
            All {bundleArtifact ? "22" : ""} pipeline artifacts in a single archive
            {sizeLabel}
          </p>
          <p className="text-xs text-slate-500 mt-1">bundle.zip</p>
        </div>
      </div>
      <a
        href={href}
        download="bundle.zip"
        className="shrink-0 inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm px-6 py-3 shadow-md transition-colors"
      >
        ⬇ Download All
      </a>
    </div>
  );
}
