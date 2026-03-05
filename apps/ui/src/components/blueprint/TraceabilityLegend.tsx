// apps/ui/src/components/blueprint/TraceabilityLegend.tsx

const NODE_ITEMS = [
  { color: "bg-indigo-500", label: "Story" },
  { color: "bg-violet-500", label: "Screen" },
  { color: "bg-teal-500",   label: "API" },
  { color: "bg-amber-500",  label: "Model" },
  { color: "bg-rose-500",   label: "NFR" },
];

function SolidLine({ color }: { color: string }) {
  return (
    <svg width="28" height="10" className="shrink-0">
      <line x1="0" y1="5" x2="28" y2="5" stroke={color} strokeWidth="2" />
      <polygon points="22,2 28,5 22,8" fill={color} />
    </svg>
  );
}

function DashedLine({ color }: { color: string }) {
  return (
    <svg width="28" height="10" className="shrink-0">
      <line x1="0" y1="5" x2="28" y2="5" stroke={color} strokeWidth="1.5" strokeDasharray="4 3" />
      <polygon points="22,2 28,5 22,8" fill={color} />
    </svg>
  );
}

export function TraceabilityLegend() {
  return (
    <div className="flex items-center gap-4 border-t border-slate-800 bg-slate-950 px-4 py-2 shrink-0 flex-wrap">
      {/* Node types */}
      <span className="text-[10px] font-semibold text-slate-600 uppercase tracking-wider shrink-0">Nodes</span>
      {NODE_ITEMS.map(({ color, label }) => (
        <div key={label} className="flex items-center gap-1.5">
          <span className={`inline-block w-2.5 h-2.5 rounded-sm ${color}`} />
          <span className="text-[11px] text-slate-400">{label}</span>
        </div>
      ))}

      <span className="text-slate-700 mx-0.5">|</span>

      {/* Edge types */}
      <span className="text-[10px] font-semibold text-slate-600 uppercase tracking-wider shrink-0">Edges</span>
      <div className="flex items-center gap-1.5">
        <SolidLine color="#818cf8" />
        <span className="text-[11px] text-slate-400">Data flow</span>
      </div>
      <div className="flex items-center gap-1.5">
        <DashedLine color="#fb7185" />
        <span className="text-[11px] text-slate-400">NFR link</span>
      </div>
      <div className="flex items-center gap-1.5">
        <DashedLine color="#fbbf24" />
        <span className="text-[11px] text-slate-400">Model relation</span>
      </div>
    </div>
  );
}

