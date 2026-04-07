"use client";

import React from "react";
import { cn } from "@/lib/utils";
import type { BlueprintData } from "@/types/blueprint";
import { LayoutGrid, Layers, Hexagon, Search, Bell, UserCircle } from "lucide-react";

interface GlobalContextNode {
  app_name?: string;
  domain?: string;
  layout?: string;
  font_family?: string;
  surface_color?: string;
  primary_color?: string;
  header_left?: string;
  header_right?: string;
  nav_items?: { id: string; label: string }[];
}

interface NativeAppShellProps {
  blueprintData?: BlueprintData & { global_context?: GlobalContextNode };
  activeScreenName: string;
  children: React.ReactNode;
}

export function NativeAppShell({ blueprintData, activeScreenName, children }: NativeAppShellProps) {
  if (!blueprintData?.global_context) {
    return <div className="relative w-full rounded-xl overflow-auto">{children}</div>;
  }

  const gc = blueprintData.global_context;
  const navItems = gc.nav_items || [];
  
  // Try to determine the active nav item by checking if the screen name maps to a nav item label
  const normalizedScreenName = activeScreenName.replace(/_/g, " ").toLowerCase();
  const rawActiveNav = navItems.find((n: {label: string}) => n.label.toLowerCase().includes(normalizedScreenName) || normalizedScreenName.includes(n.label.toLowerCase()))?.label || navItems[0]?.label || "";

  const bgColor = "#0f172a";
  const surfaceColor = gc.surface_color || "#1e293b";
  const accentColor = gc.primary_color || "#0ea5e9";

  return (
    <div 
      className="flex w-full h-[78vh] min-h-[640px] max-h-[980px] rounded-xl overflow-hidden border border-white/10 shadow-2xl relative"
      style={{ fontFamily: gc.font_family || "Inter" }}
    >
      {/* Sidebar */}
      <aside 
        className="w-[240px] shrink-0 flex flex-col border-r border-white/5"
        style={{ backgroundColor: surfaceColor }}
      >
        {/* App Logo / Name */}
        <div className="h-[60px] flex items-center px-6 gap-3 border-b border-white/5 shrink-0">
          <div 
            className="w-8 h-8 rounded-lg flex items-center justify-center text-white"
            style={{ backgroundColor: accentColor }}
          >
            <Hexagon className="w-4 h-4 fill-white flex-shrink-0" />
          </div>
          <span className="font-bold text-[15px] text-white truncate">
            {gc.app_name || "App"}
          </span>
        </div>

        {/* Navigation Items */}
        <div className="flex-1 overflow-y-auto px-3 py-6 space-y-1.5">
          <p className="px-3 text-[10px] font-bold uppercase tracking-widest text-zinc-500 mb-3">Main Navigation</p>
          {navItems.map((nav, i) => {
            const isActive = nav.label === rawActiveNav;
            return (
              <div 
                key={i}
                className={cn(
                  "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all",
                  isActive ? "text-white" : "text-zinc-400 hover:text-zinc-200 hover:bg-white/5"
                )}
                style={isActive ? { backgroundColor: `${accentColor}1A`, color: accentColor } : {}}
              >
                <Layers className="w-4 h-4" />
                <span className="truncate">{nav.label}</span>
              </div>
            );
          })}
        </div>

        {/* User Profile Footer */}
        <div className="p-4 border-t border-white/5">
          <div className="flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-white/5 transition-colors cursor-pointer">
            <UserCircle className="w-8 h-8 text-zinc-400" />
            <div className="flex-1 min-w-0">
              <p className="text-[13px] font-bold text-white truncate">Demo User</p>
              <p className="text-[11px] text-zinc-500 truncate">admin@{gc.domain || "app.com"}</p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col min-w-0" style={{ backgroundColor: bgColor }}>
        {/* Top Header */}
        <header className="h-[60px] flex items-center justify-between px-8 border-b border-white/5 shrink-0 bg-transparent">
          <div className="flex items-center gap-4 text-zinc-400">
            <h2 className="text-[15px] font-bold text-white">{gc.header_left || "Dashboard"}</h2>
          </div>
          <div className="flex items-center gap-4">
            <div className="w-64 h-9 rounded-full bg-white/5 border border-white/10 flex items-center px-3 gap-2">
              <Search className="w-3.5 h-3.5 text-zinc-500" />
              <span className="text-[12px] text-zinc-500">Search...</span>
            </div>
            <button className="w-9 h-9 rounded-full bg-white/5 border border-white/10 flex items-center justify-center text-zinc-400 hover:text-white transition-colors">
              <Bell className="w-4 h-4" />
            </button>
            <button 
              className="px-4 py-1.5 rounded-full text-[12px] font-bold text-white transition-opacity hover:opacity-90"
              style={{ backgroundColor: accentColor }}
            >
              {gc.header_right || "New Action"}
            </button>
          </div>
        </header>

        {/* Generated Screen Content / Canvas */}
        <div className="flex-1 overflow-auto relative p-6">
          {children}
        </div>
      </main>
    </div>
  );
}
