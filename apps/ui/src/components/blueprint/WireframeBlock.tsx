// apps/ui/src/components/blueprint/WireframeBlock.tsx
import { Square, Type, ToggleLeft, MousePointerClick, List, Table2 } from "lucide-react";

interface WireframeBlockProps {
  components: string[];
  screenName: string;
}

function componentIcon(name: string) {
  const n = name.toLowerCase();
  if (n.includes("button") || n.includes("submit") || n.includes("cta"))
    return <MousePointerClick className="h-3.5 w-3.5 text-indigo-400" />;
  if (n.includes("input") || n.includes("field") || n.includes("text"))
    return <Type className="h-3.5 w-3.5 text-blue-400" />;
  if (n.includes("toggle") || n.includes("switch") || n.includes("checkbox"))
    return <ToggleLeft className="h-3.5 w-3.5 text-emerald-400" />;
  if (n.includes("table") || n.includes("grid") || n.includes("list"))
    return <Table2 className="h-3.5 w-3.5 text-amber-400" />;
  if (n.includes("select") || n.includes("dropdown") || n.includes("menu"))
    return <List className="h-3.5 w-3.5 text-orange-400" />;
  return <Square className="h-3.5 w-3.5 text-slate-500" />;
}

export function WireframeBlock({ components, screenName }: WireframeBlockProps) {
  if (components.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-700/40 px-4 py-6 text-center">
        <p className="text-[8px] text-slate-600">No components defined</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-slate-700/30 bg-slate-950/40 p-3 space-y-1.5">
      {/* Mock browser chrome */}
      <div className="flex items-center gap-1.5 pb-2 border-b border-slate-700/30 mb-2">
        <div className="w-2 h-2 rounded-full bg-red-500/40" />
        <div className="w-2 h-2 rounded-full bg-yellow-500/40" />
        <div className="w-2 h-2 rounded-full bg-emerald-500/40" />
        <div className="flex-1 h-3.5 rounded bg-slate-800/80 ml-1" />
      </div>
      {components.map((comp, i) => (
        <div
          key={`${screenName}-comp-${i}`}
          className="flex items-center gap-2.5 rounded-md bg-slate-800/60 border border-slate-700/20 px-3 py-2 hover:border-slate-600/40 transition-colors"
        >
          {componentIcon(comp)}
          <span className="text-[8px] text-slate-300 font-medium truncate flex-1">
            {comp}
          </span>
          <div className="w-8 h-2 rounded-full bg-slate-700/60 shrink-0" />
        </div>
      ))}
    </div>
  );
}
