"use client";
// NavBar — always dark. Wizard context mode on /intake route.
// Theme toggle: sun/moon icon in top-right.

import { Sparkles, ChevronRight, Sun, Moon } from "lucide-react";
import { usePathname } from "next/navigation";
import { useTheme } from "@/components/ThemeProvider";

export function NavBar() {
    const pathname  = usePathname();
    const isIntake  = pathname?.startsWith("/intake");
    const { theme, toggle } = useTheme();

    return (
        <nav
            className="h-[48px] border-b px-5 flex items-center justify-between sticky top-0 z-50"
            style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}
        >
            {/* ── Brand ─────────────────────────────────────────────────── */}
            <a href="/" className="flex items-center gap-2.5 select-none shrink-0">
                <div
                    className="w-7 h-7 rounded-md flex items-center justify-center text-sm font-bold text-white shrink-0"
                    style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 10px var(--btn-glow)" }}
                >
                    AI
                </div>
                <span className="text-sm font-bold" style={{ color: "var(--text-1)" }}>
                    AIMARES
                </span>
                {!isIntake && (
                    <span
                        className="hidden sm:inline text-[10px] font-medium"
                        style={{ color: "var(--text-4)" }}
                    >
                        Requirements Engineering
                    </span>
                )}
            </a>

            {/* ── Right side ────────────────────────────────────────────── */}
            <div className="flex items-center gap-2">
                {/* Theme toggle */}
                <button
                    type="button"
                    onClick={toggle}
                    aria-label="Toggle theme"
                    className="w-8 h-8 flex items-center justify-center rounded-full border border-border-default/40 bg-chip text-text-3 hover:text-text-1 hover:bg-card-hover transition-all cursor-pointer"
                    title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                >
                    {theme === "dark"
                        ? <Sun className="w-3.5 h-3.5" />
                        : <Moon className="w-3.5 h-3.5" />
                    }
                </button>

                {/* Wizard context breadcrumb */}
                {isIntake ? (
                    <div className="flex items-center gap-1.5 text-[11px] text-text-4">
                        <span className="text-text-5">AIMARES</span>
                        <ChevronRight className="w-3 h-3 text-text-5" />
                        <span className="flex items-center gap-1 font-semibold text-accent">
                            <Sparkles className="w-3 h-3" />
                            New Requirements
                        </span>
                    </div>
                ) : (
                    <a
                        href="/"
                        className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs rounded-full font-semibold text-white transition-opacity hover:opacity-85 active:scale-95"
                        style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 8px var(--btn-glow)" }}
                    >
                        <Sparkles className="w-3 h-3" />
                        New Run
                    </a>
                )}
            </div>
        </nav>
    );
}
