"use client";

import { useEffect, useState, useMemo } from "react";
import { Search } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import type { BlueprintData } from "@/types/blueprint";

export function Omnibar({
  data,
  onSelectNode,
}: {
  data: BlueprintData;
  onSelectNode: (id: string, type: "story" | "api" | "screen") => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen((o) => {
          if (!o) { setQuery(""); setSelectedIndex(0); }
          return !o;
        });
      }
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, []);

  const items = useMemo(() => {
    const list: Array<{ id: string; type: "story" | "api" | "screen"; title: string; sub: string }> = [];
    
    data.stories.forEach(s => list.push({ id: s.id, type: "story", title: s.title || s.id, sub: s.persona || "User Story" }));
    data.devPlan?.api_endpoints.forEach(e => list.push({ id: `api__${e.method}__${e.path}`, type: "api", title: `${e.method} ${e.path}`, sub: e.purpose || "API Endpoint" }));
    data.uiuxPack?.screens.forEach(s => list.push({ id: `screen__${s.name}`, type: "screen", title: s.name, sub: s.purpose || "UI Screen" }));

    if (!query) return list;
    const q = query.toLowerCase();
    return list.filter(item => 
      item.title.toLowerCase().includes(q) || item.sub.toLowerCase().includes(q)
    );
  }, [data, query]);

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  const handleSelect = (item: typeof items[0]) => {
    onSelectNode(item.id, item.type);
    setOpen(false);
  };

  useEffect(() => {
    if (!open) return;
    const down = (e: KeyboardEvent) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex(i => Math.min(i + 1, items.length - 1));
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex(i => Math.max(i - 1, 0));
      }
      if (e.key === "Enter" && items[selectedIndex]) {
        e.preventDefault();
        handleSelect(items[selectedIndex]);
      }
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, [open, items, selectedIndex]);

  if (!open) return null;

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh] px-4">
        {/* Backdrop */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
          onClick={() => setOpen(false)}
        />

        {/* Modal */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: -20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: -20 }}
          transition={{ duration: 0.2, ease: "easeOut" }}
          className="relative w-full max-w-2xl bg-slate-900 border border-slate-700/50 rounded-2xl shadow-[0_0_50px_rgba(0,0,0,0.5)] overflow-hidden"
        >
          <div className="flex items-center px-4 py-4 border-b border-slate-800">
            <Search className="w-5 h-5 text-slate-500 mr-3" />
            <input
              type="text"
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search stories, APIs, or screens..."
              className="flex-1 bg-transparent border-none text-slate-200 text-[10px] focus:outline-none placeholder:text-slate-600"
            />
            <div className="px-2 py-1 bg-slate-800 rounded text-[7px] font-mono text-slate-400 border border-slate-700">ESC</div>
          </div>

          <div className="max-h-[50vh] overflow-y-auto p-2 custom-scrollbar">
            {items.length === 0 ? (
              <div className="px-4 py-12 text-center text-slate-500 text-[10px]">
                No results found for "{query}"
              </div>
            ) : (
              <ul className="space-y-1">
                {items.map((item: { id: string; type: "story" | "api" | "screen"; title: string; sub: string }, i: number) => (
                  <li key={item.id}>
                    <button
                      onClick={() => handleSelect(item)}
                      onMouseEnter={() => setSelectedIndex(i)}
                      className={`w-full flex items-center justify-between px-4 py-3 rounded-xl transition-all ${
                        i === selectedIndex
                          ? "bg-indigo-600/20 shadow-[0_0_15px_rgba(79,70,229,0.2)] border border-indigo-500/30"
                          : "hover:bg-slate-800/50 border border-transparent"
                      }`}
                    >
                      <div className="flex items-center gap-4 truncate">
                        <span className={`text-[7px] font-bold uppercase tracking-widest px-2 py-1 rounded text-white shrink-0 ${
                          item.type === "story" ? "bg-indigo-600" : item.type === "screen" ? "bg-violet-600" : "bg-teal-600"
                        }`}>
                          {item.type}
                        </span>
                        <div className="text-left truncate">
                          <p className={`text-[10px] font-semibold truncate transition-colors ${i === selectedIndex ? "text-indigo-200" : "text-slate-200"}`}>
                            {item.title}
                          </p>
                          <p className="text-[8px] text-slate-500 truncate">{item.sub}</p>
                        </div>
                      </div>
                      {i === selectedIndex && (
                        <span className="text-[7px] text-indigo-400 font-bold shrink-0">↵ Select</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
