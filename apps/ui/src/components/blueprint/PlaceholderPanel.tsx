// apps/ui/src/components/blueprint/PlaceholderPanel.tsx
import type { ModuleId } from "@/types/blueprint";
import {
  ClipboardList,
  Monitor,
  Code2,
  ShieldCheck,
  Package,
  Network,
  PieChart,
  Zap,
} from "lucide-react";

interface ModuleInfo {
  title: string;
  subtitle: string;
  phase: string;
  icon: React.ReactNode;
  color: string;
}

const MODULE_INFO: Record<ModuleId, ModuleInfo> = {
  overview: {
    title: "Overview Dashboard",
    subtitle: "Command Center for your Blueprint.",
    phase: "Phase 1",
    icon: <PieChart className="w-8 h-8" />,
    color: "text-indigo-400",
  },
  stories: {
    title: "User Stories",
    subtitle:
      "All requirements grouped by journey and persona, with acceptance criteria, flow steps, and NFR links.",
    phase: "Phase 2",
    icon: <ClipboardList className="w-8 h-8" />,
    color: "text-blue-400",
  },
  uiux: {
    title: "UI/UX Specifications",
    subtitle:
      "Screen cards, wireframe component blocks, design tokens, and information architecture.",
    phase: "Phase 3",
    icon: <Monitor className="w-8 h-8" />,
    color: "text-emerald-400",
  },
  technical: {
    title: "API & Technical Specs",
    subtitle:
      "REST endpoints, data models, UI contracts, and NFR controls derived from the dev plan.",
    phase: "Phase 4",
    icon: <Code2 className="w-8 h-8" />,
    color: "text-amber-400",
  },
  prototype: {
    title: "Prototype Orchestrator",
    subtitle:
      "Transform technical requirements into a high-fidelity interactive prototype with navigation, forms, and core flows.",
    phase: "Phase 4.5",
    icon: <Zap className="w-8 h-8" />,
    color: "text-yellow-400",
  },
  quality: {
    title: "Quality Report",
    subtitle:
      "INVEST/ISO scores, ambiguity findings, gap coverage, loop history, and pass/warn status.",
    phase: "Phase 5",
    icon: <ShieldCheck className="w-8 h-8" />,
    color: "text-purple-400",
  },
  artifacts: {
    title: "Generated Artifacts",
    subtitle:
      "Download grid for all generated files (SRS, stories, UIUX spec, dev plan, reports, bundle.zip).",
    phase: "Phase 6",
    icon: <Package className="w-8 h-8" />,
    color: "text-rose-400",
  },
  prototype: {
    title: "Prototype Preview",
    subtitle:
      "Interactive generated prototype preview assembled from UI screens and linked requirements.",
    phase: "Phase 7",
    icon: <Monitor className="w-8 h-8" />,
    color: "text-cyan-400",
  },
  traceability: {
    title: "Traceability Graph",
    subtitle:
      "Interactive graph linking User Stories → Screens → API Endpoints → Data Models → NFR Controls.",
    phase: "Phase 7",
    icon: <Network className="w-8 h-8" />,
    color: "text-teal-400",
  },
};

interface PlaceholderPanelProps {
  moduleId: ModuleId;
  count?: number;
}

export function PlaceholderPanel({ moduleId, count }: PlaceholderPanelProps) {
  const info = MODULE_INFO[moduleId];
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-center px-12 py-16">
      <div className={info.color}>{info.icon}</div>
      <div className="space-y-2">
        <p className="text-[10px] font-semibold text-slate-100">{info.title}</p>
        <p className="text-[10px] text-slate-400 max-w-md leading-relaxed">
          {info.subtitle}
        </p>
      </div>
      {count !== undefined && count > 0 && (
        <p className="text-[10px] font-bold tabular-nums text-slate-200">{count}</p>
      )}
      <span className="mt-2 rounded-full border border-slate-700 bg-slate-800/60 px-4 py-1.5 text-[8px] text-slate-400">
        Coming in {info.phase}
      </span>
    </div>
  );
}
