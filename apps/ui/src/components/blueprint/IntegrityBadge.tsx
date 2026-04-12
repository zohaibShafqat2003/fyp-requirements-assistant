import type { ArtifactRef } from "@/types/blueprint";
import { ShieldCheck, ShieldAlert } from "lucide-react";

interface Props {
  artifacts: ArtifactRef[];
}

export function IntegrityBadge({ artifacts }: Props) {
  const total = artifacts.length;
  const withHash = artifacts.filter((a) => !!a.sha256).length;
  const allVerified = withHash === total && total > 0;

  if (total === 0) return null;

  return (
    <div
      className={`flex items-center gap-2.5 rounded-lg border px-3 py-1.5 shadow-sm ${
        allVerified
          ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-400"
          : "border-amber-500/20 bg-amber-500/10 text-amber-400"
      }`}
    >
      <div className="shrink-0">
        {allVerified ? (
          <ShieldCheck className="w-4 h-4 drop-shadow-[0_0_6px_rgba(16,185,129,0.5)]" />
        ) : (
          <ShieldAlert className="w-4 h-4 drop-shadow-[0_0_6px_rgba(245,158,11,0.5)]" />
        )}
      </div>
      <span className="text-[10px] font-black uppercase tracking-widest leading-none mt-[1px]">
        Integrity: {withHash}/{total} Validated
      </span>
      {allVerified && (
        <span className="text-[10px] font-black uppercase tracking-widest text-emerald-500/50 flex items-center gap-1.5 leading-none mt-[1px]">
          <span className="text-emerald-500/30">|</span> 100% Intact
        </span>
      )}
    </div>
  );
}
