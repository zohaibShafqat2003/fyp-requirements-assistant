"use client";
// ThemeProvider — manages dark/light mode with localStorage persistence.
// Wraps the app in layout.tsx including the <html> class toggle.

import { createContext, useContext, useEffect, useState, useCallback } from "react";

type Theme = "dark" | "light";

interface ThemeCtx {
    theme: Theme;
    toggle: () => void;
}

const Ctx = createContext<ThemeCtx>({ theme: "dark", toggle: () => { } });

export function useTheme() { return useContext(Ctx); }

const STORAGE_KEY = "aimares_theme";

export function ThemeProvider({ children }: { children: React.ReactNode }) {
    const [theme, setTheme] = useState<Theme>("dark");
    const [mounted, setMounted] = useState(false);

    // Read saved preference on mount
    useEffect(() => {
        const saved = localStorage.getItem(STORAGE_KEY) as Theme | null;
        if (saved === "light" || saved === "dark") setTheme(saved);
        setMounted(true);
    }, []);

    // Sync <html> class + localStorage whenever theme changes
    useEffect(() => {
        if (!mounted) return;
        const html = document.documentElement;
        html.classList.remove("dark", "light");
        html.classList.add(theme);
        html.style.colorScheme = theme;
        localStorage.setItem(STORAGE_KEY, theme);
    }, [theme, mounted]);

    const toggle = useCallback(() => {
        setTheme(prev => prev === "dark" ? "light" : "dark");
    }, []);

    // Prevent flash of wrong theme
    if (!mounted) return null;

    return <Ctx.Provider value={{ theme, toggle }}>{children}</Ctx.Provider>;
}
