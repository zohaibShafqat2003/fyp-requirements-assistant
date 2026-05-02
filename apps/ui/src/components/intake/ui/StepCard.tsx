"use client";

import * as React from "react";
import { useTheme } from "@/components/ThemeProvider";

interface Props {
    title: string;
    hint?: string;
    children: React.ReactNode;
    className?: string;
    /** Accent left-border variant — use for the primary card on each step */
    accent?: boolean;
    /** Optional Lucide icon rendered beside the title */
    icon?: React.ReactNode;
}

export function StepCard({ title, hint, children, className = "", accent = false, icon }: Props) {
    const { theme } = useTheme();
    const isLight = theme === "light";

    const variantClass = accent
      ? (isLight
          ? "bg-card-accent/90 border-accent/40 ring-1 ring-accent/20"
          : "bg-[#131A2A]/60 backdrop-blur-xl border-accent/40 ring-1 ring-accent/20")
      : (isLight
          ? "bg-card border-border-default/30 hover:border-border-default/50 hover:bg-card-hover"
          : "bg-[#0d131f]/40 backdrop-blur-md border-border-default/30 hover:border-border-default/50 hover:bg-[#131A2A]/40");

    return (
        <div
            className={`rounded-xl ${accent ? "p-7" : "p-5"} space-y-4 transition-all duration-200 overflow-hidden relative border ${variantClass} ${className}`}
            style={accent ? { boxShadow: isLight ? "0 0 24px rgba(6,182,212,0.06), inset 0 1px 0 0 rgba(0,0,0,0.03)" : "0 0 32px rgba(6,182,212,0.1), inset 0 1px 0 0 rgba(255,255,255,0.08), inset 0 0 0 1px rgba(255,255,255,0.02)" } : { boxShadow: isLight ? "inset 0 1px 0 0 rgba(0,0,0,0.03)" : "inset 0 1px 0 0 rgba(255,255,255,0.04)" }}
        >
            {/* Accent left bar */}
            {accent && (
                <div className="absolute left-0 top-3 bottom-3 w-[3px] rounded-r-full bg-accent-solid"
                  style={{ boxShadow: "2px 0 8px var(--btn-glow)" }} />
            )}
            <div>
                <div className="flex items-center gap-2">
                  {icon && <span className="shrink-0">{icon}</span>}
                                    <h3 className={`${accent ? "text-[1.375rem]" : "text-xl"} font-semibold text-text-1 tracking-tight`}>{title}</h3>
                </div>
                {hint && (
                                        <p className="text-lg mt-1 leading-relaxed text-text-4">{hint}</p>
                )}
            </div>
            {children}
        </div>
    );
}

interface FieldProps {
    label: string;
    hint?: string;
    required?: boolean;
    children: React.ReactNode;
}

export function FieldGroup({ label, hint, required, children }: FieldProps) {
    return (
        <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-base font-semibold tracking-wide uppercase text-text-3">
                {label}
                {required && <span className="text-base font-bold px-1.5 py-[1px] rounded bg-white/[0.04] border border-border-default/40 text-text-4 normal-case tracking-wider">Required</span>}
            </label>
            {hint && (
                <p className="text-lg leading-relaxed text-text-5">{hint}</p>
            )}
            {children}
        </div>
    );
}
