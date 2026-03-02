"use client";
// NavBar — dark/light aware with theme toggle

import { useTheme } from "./ThemeProvider";
import { Sun, Moon } from "lucide-react";

export function NavBar() {
    const { theme, toggle } = useTheme();

    return (
        <nav className="h-[48px] border-b px-6 flex items-center justify-between sticky top-0 z-50 transition-colors duration-200"
            style={{ backgroundColor: "var(--nav)", borderColor: "var(--border)" }}>
            <a href="/" className="flex items-center gap-2.5 group">
                <div className="w-7 h-7 rounded-md flex items-center justify-center text-sm font-bold text-white"
                    style={{ backgroundColor: "var(--accent-solid)", boxShadow: `0 0 10px var(--btn-glow)` }}>
                    AI
                </div>
                <div className="flex items-center gap-1.5">
                    <span className="text-sm font-bold transition-colors" style={{ color: "var(--text-1)" }}>
                        AIMARES
                    </span>
                    <span className="text-[10px]" style={{ color: "var(--text-3)" }}>Requirements Engineering</span>
                </div>
            </a>
            <div className="flex items-center gap-1">
                {/* Theme toggle */}
                <button
                    type="button"
                    onClick={toggle}
                    className="p-2 rounded-md transition-all"
                    style={{ color: "var(--text-3)" }}
                    aria-label="Toggle theme"
                    title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
                >
                    {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
                </button>
                <a href="/" className="px-3 py-1.5 text-sm rounded-md transition-all"
                    style={{ color: "var(--text-3)" }}>
                    Home
                </a>
                <a href="/sessions/demo" className="px-3 py-1.5 text-sm rounded-md font-medium transition-all"
                    style={{ color: "var(--accent)" }}>
                    L1 DDA Preview
                </a>
            </div>
        </nav>
    );
}
