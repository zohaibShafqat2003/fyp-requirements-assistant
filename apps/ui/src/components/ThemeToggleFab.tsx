"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "@/components/ThemeProvider";

export function ThemeToggleFab() {
  const { theme, toggle } = useTheme();
  const isDark = theme === "dark";

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
      className="fixed bottom-4 right-4 z-50 inline-flex items-center gap-2 rounded-full border border-border-default bg-card px-3 py-2 text-[11px] font-bold uppercase tracking-[0.2em] text-text-2 shadow-[0_10px_24px_rgba(0,0,0,0.25)] transition-all hover:border-border-strong hover:bg-card-hover hover:text-text-1 focus:outline-none"
    >
      {isDark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
      <span>{isDark ? "Light" : "Dark"}</span>
    </button>
  );
}
