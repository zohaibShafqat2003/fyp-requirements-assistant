// apps/ui/src/components/blueprint/QualityGauge.tsx
"use client";

interface Props {
  score: number; // 0.0 – 1.0 (or 0–100)
  size?: number; // SVG width/height in px, default 120
}

function getColor(score: number): string {
  if (score >= 0.75) return "#22c55e"; // green-500
  if (score >= 0.5) return "#f59e0b"; // amber-500
  return "#ef4444"; // red-500
}

export function QualityGauge({ score, size = 120 }: Props) {
  const rawPct = score > 1 ? score : score * 100;
  const pct = Math.max(0, Math.min(100, rawPct));
  const normalized = pct / 100;
  const color = getColor(normalized);
  const pctDisplay = (Math.trunc(pct * 100) / 100).toFixed(2);

  // SVG arc parameters — 270° sweep starting at 135° (bottom-left)
  const radius = 44;
  const cx = size / 2;
  const cy = size / 2;
  const startAngle = 135; // degrees
  const sweepAngle = 270; // total sweep
  const filledSweep = sweepAngle * normalized;

  function polarToCart(angleDeg: number, r: number) {
    const rad = ((angleDeg - 90) * Math.PI) / 180;
    return {
      x: cx + r * Math.cos(rad),
      y: cy + r * Math.sin(rad),
    };
  }

  function describeArc(startDeg: number, endDeg: number, r: number): string {
    const s = polarToCart(startDeg, r);
    const e = polarToCart(endDeg, r);
    const largeArc = endDeg - startDeg > 180 ? 1 : 0;
    return `M ${s.x} ${s.y} A ${r} ${r} 0 ${largeArc} 1 ${e.x} ${e.y}`;
  }

  const trackPath = describeArc(startAngle, startAngle + sweepAngle, radius);
  const filledPath =
    filledSweep > 0
      ? describeArc(startAngle, startAngle + filledSweep, radius)
      : null;

  return (
    <div className="flex flex-col items-center gap-1">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {/* Track */}
        <path
          d={trackPath}
          fill="none"
          stroke="rgba(255,255,255,0.05)" /* zinc-800 equivalent */
          strokeWidth="8"
          strokeLinecap="round"
        />
        {/* Filled arc */}
        {filledPath && (
          <path
            d={filledPath}
            fill="none"
            stroke={color}
            strokeWidth="8"
            strokeLinecap="round"
          />
        )}
        {/* Center percentage */}
        <text
          x={cx}
          y={cy + 8}
          textAnchor="middle"
          fontSize="24"
          fontWeight="900"
          fill={color}
          style={{ letterSpacing: "-0.05em" }}
        >
          {pctDisplay}%
        </text>
      </svg>
      <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-600 mt-2">Sys Quality</p>
    </div>
  );
}
