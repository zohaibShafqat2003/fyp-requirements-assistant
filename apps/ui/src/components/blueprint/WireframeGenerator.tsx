"use client";

import { memo } from "react";
import { Layout, Table, BarChart3, Edit3, List, CreditCard, LayoutDashboard } from "lucide-react";

/**
 * Parses generic component names from the AI JSON (like "SettingsForm", "UserTable", "SalesChart")
 * and maps them to structural skeleton layouts.
 */
function classifyComponent(name: string) {
  const n = name.toLowerCase();
  if (n.includes("nav") || n.includes("header")) return "navbar";
  if (n.includes("side") || n.includes("menu")) return "sidebar";
  if (n.includes("table") || n.includes("grid") || n.includes("datatable")) return "table";
  if (n.includes("form") || n.includes("input") || n.includes("edit")) return "form";
  if (n.includes("chart") || n.includes("graph")) return "chart";
  if (n.includes("stat") || n.includes("metric") || n.includes("kpi") || n.includes("card")) return "card";
  if (n.includes("list") || n.includes("feed") || n.includes("timeline")) return "list";
  return "generic";
}

// ── Skeleton UI Blocks ────────────────────────────────────────────────────────

const NavSkeleton = () => (
  <div className="w-full h-8 bg-zinc-900/80 border-b border-white/5 flex items-center px-4 gap-4 shrink-0 shadow-sm relative z-10">
    <div className="w-1 h-3 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.6)]"></div>
    <div className="w-16 h-1.5 bg-zinc-700/80 rounded-full"></div>
    <div className="ml-auto flex gap-3">
      <div className="w-8 h-1.5 bg-zinc-700/80 rounded-full"></div>
      <div className="w-8 h-1.5 bg-zinc-700/80 rounded-full"></div>
      <div className="w-4 h-4 rounded-full bg-zinc-800/80 border border-zinc-700"></div>
    </div>
  </div>
);

const SidebarSkeleton = () => (
  <div className="w-16 h-full bg-zinc-950/80 border-r border-white/5 flex flex-col p-3 gap-4 shrink-0 relative z-0">
    {[1, 2, 3, 4].map(i => (
      <div key={i} className={`w-full h-1.5 rounded-full shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] ${i === 1 ? 'bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.5)]' : 'bg-zinc-800'}`}></div>
    ))}
  </div>
);

const TableSkeleton = () => (
  <div className="flex-1 bg-zinc-900/40 rounded-xl border border-white/5 p-4 flex flex-col overflow-hidden relative group hover:border-blue-500/20 transition-all shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
    <div className="absolute top-3 right-3 text-zinc-600 group-hover:text-blue-400 transition-colors"><Table className="w-3.5 h-3.5" /></div>
    <div className="flex gap-3 mb-4 border-b border-white/5 pb-3">
      <div className="w-1/4 h-1.5 bg-zinc-700/80 rounded-full"></div>
      <div className="w-1/4 h-1.5 bg-zinc-700/80 rounded-full"></div>
      <div className="w-1/4 h-1.5 bg-zinc-700/80 rounded-full"></div>
    </div>
    <div className="flex flex-col gap-3">
      {[1, 2, 3].map(i => (
        <div key={i} className="flex gap-3 items-center">
          <div className="w-4 h-4 rounded bg-blue-500/5 border border-blue-500/20 shrink-0 shadow-sm"></div>
          <div className="w-1/3 h-1.5 bg-zinc-700 rounded-full"></div>
          <div className="w-1/4 h-1.5 bg-zinc-700 rounded-full"></div>
        </div>
      ))}
    </div>
  </div>
);

const FormSkeleton = () => (
  <div className="flex-1 bg-zinc-900/40 rounded-xl border border-white/5 p-4 flex flex-col gap-4 relative group hover:border-blue-500/20 transition-all shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
    <div className="absolute top-3 right-3 text-zinc-600 group-hover:text-blue-400 transition-colors"><Edit3 className="w-3.5 h-3.5" /></div>
    <div className="w-1/3 h-2 bg-zinc-700/80 rounded-full mb-2"></div>
    {[1, 2].map(i => (
      <div key={i} className="space-y-2">
        <div className="w-1/4 h-1.5 bg-zinc-600 rounded-full"></div>
        <div className="w-full h-6 bg-zinc-950/60 border border-white/5 shadow-inner rounded-md"></div>
      </div>
    ))}
    <div className="mt-auto self-end w-14 h-5 bg-blue-500 border border-blue-400/50 rounded-md shadow-[0_0_8px_rgba(59,130,246,0.3)]"></div>
  </div>
);

const ChartSkeleton = () => (
  <div className="w-full h-24 bg-zinc-900/40 rounded-xl border border-white/5 p-3 flex items-end gap-1.5 relative group shrink-0 justify-center hover:border-blue-500/20 transition-all shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
    <div className="absolute top-3 right-3 text-zinc-600 group-hover:text-emerald-400 transition-colors"><BarChart3 className="w-3.5 h-3.5" /></div>
    {[30, 60, 40, 80, 50, 90, 70].map((h, i) => (
      <div key={i} className="flex-1 rounded-t-sm bg-gradient-to-t from-blue-900/40 to-blue-500/30 border-t border-blue-400/50" style={{ height: `${h}%` }}></div>
    ))}
  </div>
);

const StatCardsSkeleton = () => (
  <div className="w-full flex gap-3 shrink-0 relative group">
    <div className="absolute -top-4 right-0 text-zinc-600 group-hover:text-rose-400 transition-colors"><CreditCard className="w-3.5 h-3.5" /></div>
    {[1, 2, 3].map(i => (
      <div key={i} className="flex-1 h-14 bg-zinc-900/40 rounded-xl border border-white/5 p-3 flex flex-col justify-between hover:border-blue-500/20 transition-all shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
        <div className="w-5 h-5 rounded-full bg-zinc-800 border border-white/5"></div>
        <div className="w-3/4 h-1.5 bg-zinc-600/80 rounded-full"></div>
      </div>
    ))}
  </div>
);

const ListSkeleton = () => (
  <div className="flex-1 bg-zinc-900/40 rounded-xl border border-white/5 p-4 flex flex-col gap-3 relative group hover:border-blue-500/20 transition-all shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
    <div className="absolute top-3 right-3 text-zinc-600 group-hover:text-violet-400 transition-colors"><List className="w-3.5 h-3.5" /></div>
    {[1, 2, 3, 4].map(i => (
      <div key={i} className="flex items-center gap-3 border-b border-white/5 pb-2">
        <div className="w-7 h-7 rounded-full bg-zinc-800/80 border border-white/5 shadow-sm"></div>
        <div className="flex flex-col gap-1.5 w-full">
          <div className="w-3/4 h-1.5 bg-zinc-600/80 rounded-full"></div>
          <div className="w-1/2 h-1 bg-zinc-700/80 rounded-full"></div>
        </div>
      </div>
    ))}
  </div>
);

const GenericSkeleton = () => (
  <div className="flex-1 bg-zinc-900/40 rounded-xl border border-white/5 flex items-center justify-center relative group min-h-[48px] shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]">
    <div className="absolute top-3 right-3 text-zinc-600 group-hover:text-zinc-400 transition-colors"><LayoutDashboard className="w-3.5 h-3.5" /></div>
    <div className="w-10 h-10 rounded-lg shrink-0 bg-zinc-800/80 shadow-inner"></div>
  </div>
);

// ── Generator Engine ───────────────────────────────────────────────────────────

export const WireframeGenerator = memo(function WireframeGenerator({
  components,
  className = "",
}: {
  components?: string[];
  className?: string;
}) {
  if (!components || components.length === 0) {
    return (
      <div className={`flex items-center justify-center bg-slate-900/50 rounded-xl border border-dashed border-slate-700/50 flex-col gap-2 text-slate-600 ${className}`}>
        <Layout className="w-6 h-6" />
        <span className="text-[10px] uppercase tracking-widest font-black">Empty Layout</span>
      </div>
    );
  }

  const types = Array.from(new Set(components.map(classifyComponent)));
  const hasNav = types.includes("navbar");
  const hasSide = types.includes("sidebar");
  const mains = types.filter(t => t !== "navbar" && t !== "sidebar");

  return (
    <div className={`overflow-hidden rounded-xl border border-white/5 bg-zinc-950 flex flex-col shadow-xl ${className}`}>
      {/* Pro Terminal Window chrome */}
      <div className="h-6 w-full bg-zinc-950 border-b border-white/5 flex items-center px-4 gap-2 shrink-0 shadow-sm relative z-10">
        <div className="flex items-center justify-center w-2 h-2 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.6)] animate-pulse" />
        <span className="text-[10px] font-black uppercase tracking-widest text-zinc-600 ml-1">UI Engine</span>
      </div>

      {hasNav && <NavSkeleton />}

      <div className="flex flex-1 overflow-hidden">
        {hasSide && <SidebarSkeleton />}

        <div className="flex-1 p-3 flex flex-col gap-3 overflow-hidden">
          {mains.includes("card") && <StatCardsSkeleton />}

          <div className={`flex-1 flex gap-3 ${mains.length > 2 ? 'flex-col sm:flex-row' : 'flex-col'}`}>
            {mains.includes("chart") && <ChartSkeleton />}

            {mains.map(t => {
              if (t === "card" || t === "chart") return null;
              if (t === "table") return <TableSkeleton key={t} />;
              if (t === "form") return <FormSkeleton key={t} />;
              if (t === "list") return <ListSkeleton key={t} />;
              return <GenericSkeleton key={t} />;
            })}

            {mains.length === 1 && <GenericSkeleton />}
          </div>
        </div>
      </div>
    </div>
  );
});
