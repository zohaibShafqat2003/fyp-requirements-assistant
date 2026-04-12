// apps/ui/src/components/blueprint/IntegrityBadge.tsx
import type { ArtifactRef } from "@/types/blueprint";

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
      className={`flex items-center gap-2 rounded-lg border px-4 py-2 text-sm ${
        allVerified
          ? "border-green-600/40 bg-green-500/10 text-green-400"
          : "border-yellow-600/40 bg-yellow-500/10 text-yellow-400"
      }`}
    >
      <span className="text-base">{allVerified ? "✅" : "⚠️"}</span>
      <span className="font-semibold">
        Integrity: {withHash}/{total} checksums verified
      </span>
      {allVerified && (
        <span className="ml-1 text-xs font-normal opacity-75">
          All files intact
        </span>
      )}
    </div>
  );
}
