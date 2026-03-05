"use client";
// NavBar — always dark, with New Run CTA

import { Sparkles } from "lucide-react";

export function NavBar() {
    return (
        <nav
            className="h-[48px] border-b px-5 flex items-center justify-between sticky top-0 z-50"
            style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}
        >
            {/* ── Brand ─────────────────────────────────────────────────── */}
            <a href="/" className="flex items-center gap-2.5 select-none">
                <div
                    className="w-7 h-7 rounded-md flex items-center justify-center text-sm font-bold text-white shrink-0"
                    style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 10px var(--btn-glow)" }}
                >
                    AI
                </div>
                <span className="text-sm font-bold" style={{ color: "var(--text-1)" }}>
                    AIMARES
                </span>
                <span
                    className="hidden sm:inline text-[10px] font-medium"
                    style={{ color: "var(--text-4)" }}
                >
                    Requirements Engineering
                </span>
            </a>

            {/* ── New Run ───────────────────────────────────────────────── */}
            <a
                href="/"
                className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs rounded-full font-semibold text-white transition-opacity hover:opacity-85 active:scale-95"
                style={{ backgroundColor: "var(--accent-solid)", boxShadow: "0 0 8px var(--btn-glow)" }}
            >
                <Sparkles className="w-3 h-3" />
                New Run
            </a>
        </nav>
    );
}
