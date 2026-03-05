// apps/ui/src/components/pipeline/StreamLog.tsx
"use client";
import { useEffect, useRef } from "react";
import type { TraceEvent } from "@/types/pipeline";

interface StreamLogProps {
  events: TraceEvent[];
}

function formatEvent(ev: TraceEvent): {
  time: string;
  icon: string;
  label: string;
  detail?: string;
  colorClass: string;
  bgClass: string;
} {
  const time = ev.ts ? new Date(ev.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "—";
  const agent = typeof ev.agent === "string" ? ev.agent : null;

  switch (ev.type) {
    case "step_started":
      return {
        time,
        icon: "▶",
        label: `${ev.step_name} started`,
        detail: agent ?? undefined,
        colorClass: "text-blue-300",
        bgClass: "bg-blue-950/30 border-blue-800/30",
      };
    case "step_completed":
      return {
        time,
        icon: "✓",
        label: `${ev.step_name} completed`,
        detail: agent ?? undefined,
        colorClass: "text-emerald-300",
        bgClass: "bg-emerald-950/30 border-emerald-800/30",
      };
    case "step_failed":
      return {
        time,
        icon: "✗",
        label: `${ev.step_name} failed`,
        detail: ev.error_message ?? undefined,
        colorClass: "text-red-300",
        bgClass: "bg-red-950/30 border-red-800/30",
      };
    case "run_completed":
      return {
        time,
        icon: "✔",
        label: "Run completed",
        colorClass: "text-emerald-200",
        bgClass: "bg-emerald-950/50 border-emerald-700/40",
      };
    case "run_failed":
      return {
        time,
        icon: "✘",
        label: "Run failed",
        colorClass: "text-red-200",
        bgClass: "bg-red-950/50 border-red-700/40",
      };
    case "ui.node.progress":
      return {
        time,
        icon: "⚡",
        label: typeof ev.message === "string" ? ev.message : "Progress update",
        detail: typeof ev.node_id === "string" ? ev.node_id : undefined,
        colorClass: "text-indigo-300",
        bgClass: "bg-indigo-950/20 border-indigo-800/20",
      };
    case "af.shadow_compare":
      // suppress noisy internal events
      return {
        time,
        icon: "~",
        label: "af.shadow_compare",
        colorClass: "text-slate-600",
        bgClass: "border-transparent",
      };
    default: {
      return {
        time,
        icon: "·",
        label: String(ev.type),
        detail: agent ?? undefined,
        colorClass: "text-slate-500",
        bgClass: "border-transparent",
      };
    }
  }
}

export function StreamLog({ events }: StreamLogProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events]);

  // Filter out shadow_compare noise by default
  const visible = events.filter((e) => e.type !== "af.shadow_compare");

  if (visible.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3 text-slate-600">
        <span className="text-2xl animate-pulse">◉</span>
        <p className="text-xs font-mono">Waiting for trace events…</p>
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-4 space-y-1.5 bg-slate-950">
      {visible.map((ev, i) => {
        const { time, icon, label, detail, colorClass, bgClass } = formatEvent(ev);
        return (
          <div
            key={i}
            className={[
              "flex items-start gap-3 rounded-md border px-3 py-2",
              bgClass,
            ].join(" ")}
          >
            {/* Timestamp */}
            <span className="text-[10px] text-slate-600 shrink-0 tabular-nums mt-0.5 font-mono">
              {time}
            </span>
            {/* Icon */}
            <span className={`shrink-0 font-bold text-sm leading-none mt-px ${colorClass}`}>
              {icon}
            </span>
            {/* Content */}
            <div className="min-w-0 flex-1">
              <p className={`text-sm font-medium leading-tight ${colorClass}`}>{label}</p>
              {detail && (
                <p className="text-[10px] text-slate-500 font-mono mt-0.5 truncate">{detail}</p>
              )}
            </div>
          </div>
        );
      })}
      <div ref={bottomRef} />
    </div>
  );
}
