// apps/ui/src/components/blueprint/SandpackPrototype.tsx
"use client";

import React, { useState } from "react";
import { 
  SandpackProvider, 
  SandpackLayout, 
  SandpackCodeEditor, 
  SandpackPreview,
  SandpackFileExplorer,
  useSandpack
} from "@codesandbox/sandpack-react";
import { 
  Maximize2, 
  Minimize2, 
  Code2, 
  Eye, 
  Download, 
  Copy, 
  CheckCircle2,
  RefreshCw,
  ExternalLink
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";

interface SandpackPrototypeProps {
  code: string;
  chatId: string;
  onRefresh?: () => void;
}

export function SandpackPrototype({ code, chatId, onRefresh }: SandpackPrototypeProps) {
  const [viewMode, setViewMode] = useState<"preview" | "code" | "both">("preview");
  const [isFullScreen, setIsFullScreen] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleCopyCode = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const files = {
    "/App.tsx": code,
    "/index.tsx": `
import React, { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import App from "./App";

const root = createRoot(document.getElementById("root"));
root.render(
  <StrictMode>
    <App />
  </StrictMode>
);`,
    "/styles.css": `
@tailwind base;
@tailwind components;
@tailwind utilities;

body {
  margin: 0;
  padding: 0;
  background: #09090b;
  color: #fafafa;
  font-family: sans-serif;
}
`
  };

  return (
    <div className={cn(
      "flex flex-col bg-zinc-950 border border-white/5 rounded-2xl overflow-hidden shadow-2xl transition-all",
      isFullScreen ? "fixed inset-4 z-[100]" : "h-full w-full"
    )}>
      {/* Header Bar */}
      <div className="h-14 flex items-center justify-between px-6 bg-zinc-900/50 border-b border-white/5 backdrop-blur-xl">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2 px-3 py-1 bg-blue-600/10 border border-blue-500/20 rounded-lg">
            <div className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
            <span className="text-[7px] font-black text-blue-400 uppercase tracking-widest">Sandpack Engine</span>
          </div>
          <div className="h-4 w-px bg-white/10" />
          <p className="text-[8px] font-bold text-zinc-400 font-mono truncate max-w-[200px]">{chatId}</p>
        </div>

        <div className="flex items-center gap-1.5 p-1 bg-black/40 rounded-xl border border-white/5">
          <ToggleButton 
            active={viewMode === "preview"} 
            onClick={() => setViewMode("preview")} 
            icon={Eye} 
            label="Live" 
          />
          <ToggleButton 
            active={viewMode === "code"} 
            onClick={() => setViewMode("code")} 
            icon={Code2} 
            label="Source" 
          />
          <ToggleButton 
            active={viewMode === "both"} 
            onClick={() => setViewMode("both")} 
            icon={ExternalLink} 
            label="Split" 
          />
        </div>

        <div className="flex items-center gap-3">
          <button 
            onClick={handleCopyCode}
            className="p-2.5 text-zinc-500 hover:text-white hover:bg-white/5 rounded-xl transition-all relative overflow-hidden group"
          >
            {copied ? <CheckCircle2 className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
          </button>
          {onRefresh && (
            <button 
              onClick={onRefresh}
              className="p-2.5 text-zinc-500 hover:text-white hover:bg-white/5 rounded-xl transition-all"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          )}
          <button 
            onClick={() => setIsFullScreen(!isFullScreen)}
            className="p-2.5 text-zinc-500 hover:text-white hover:bg-white/5 rounded-xl transition-all"
          >
            {isFullScreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Main Sandbox Area */}
      <div className="flex-1 min-h-0 bg-black relative">
        <SandpackProvider
          template="react-ts"
          theme="dark"
          files={files}
          customSetup={{
            dependencies: {
              "lucide-react": "latest",
              "framer-motion": "latest",
              "clsx": "latest",
              "tailwind-merge": "latest",
              "lucide": "latest"
            }
          }}
          options={{
            externalResources: ["https://cdn.tailwindcss.com"]
          }}
        >
          <SandpackLayout className="!border-none !rounded-none h-full !bg-black">
            {/* View Switcher Logic */}
            {(viewMode === "code" || viewMode === "both") && (
              <SandpackCodeEditor 
                showLineNumbers 
                showTabs={false}
                className="flex-1 h-full !bg-black font-mono text-[10px]" 
              />
            )}
            {(viewMode === "preview" || viewMode === "both") && (
              <SandpackPreview 
                showNavigator={false} 
                showOpenInCodeSandbox={false}
                className="flex-1 h-full !bg-white" 
              />
            )}
          </SandpackLayout>
        </SandpackProvider>
      </div>

      {/* Footer Info */}
      <div className="h-10 bg-zinc-950 border-t border-white/5 flex items-center justify-between px-6">
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-2">
            <span className="text-[7px] font-black text-zinc-600 uppercase tracking-widest">Runtime</span>
            <span className="text-[7px] font-black text-blue-500 uppercase tracking-widest bg-blue-500/10 px-1.5 py-0.5 rounded border border-blue-500/20">V0-Native</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[7px] font-black text-zinc-600 uppercase tracking-widest">Compiler</span>
            <span className="text-[7px] font-black text-zinc-400 uppercase tracking-widest">Infinity-Sandpack v1.0</span>
          </div>
        </div>
        <p className="text-[7px] font-black text-zinc-600 uppercase tracking-widest flex items-center gap-2">
          <CheckCircle2 className="w-3 h-3" />
          Synchronized with Project State
        </p>
      </div>
    </div>
  );
}

function ToggleButton({ active, onClick, icon: Icon, label }: { active: boolean, onClick: () => void, icon: any, label: string }) {
  return (
    <button 
      onClick={onClick}
      className={cn(
        "flex items-center gap-2 px-3 py-1.5 rounded-lg text-[7px] font-black uppercase tracking-widest transition-all",
        active 
          ? "bg-blue-600 text-white shadow-[0_4px_12px_rgba(37,99,235,0.3)] border border-blue-400/20" 
          : "text-zinc-500 hover:text-zinc-300 hover:bg-white/5"
      )}
    >
      <Icon className="w-3.5 h-3.5" />
      {label}
    </button>
  );
}
