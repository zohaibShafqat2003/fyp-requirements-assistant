// apps/ui/src/components/blueprint/DesignTokens.tsx
import { Palette, Type, Ruler } from "lucide-react";
import type { DesignTokens as DesignTokensType } from "@/types/blueprint";

interface DesignTokensProps {
  tokens: DesignTokensType;
}

function extractColor(token: string): string | null {
  const hex = token.match(/#[0-9a-fA-F]{3,8}/);
  if (hex) return hex[0];
  const rgb = token.match(/rgb[a]?\([^)]+\)/);
  if (rgb) return rgb[0];
  return null;
}

export function DesignTokens({ tokens }: DesignTokensProps) {
  const colors = tokens.colors ?? [];
  const typography = tokens.typography ?? [];
  const spacing = tokens.spacing ?? [];
  const hasContent = colors.length > 0 || typography.length > 0 || spacing.length > 0;

  if (!hasContent) return null;

  return (
    <div className="space-y-12">
      {/* ── System Variables ── */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
        
        {/* Color Matrix */}
        {colors.length > 0 && (
          <div className="space-y-6">
            <div className="flex items-center gap-3 px-1">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,1)]" />
              <h3 className="text-[11px] font-black text-zinc-500 uppercase tracking-[0.3em]">Chromatic Core</h3>
            </div>
            
            <div className="grid grid-cols-1 gap-2.5">
              {colors.map((token, i) => {
                const color = extractColor(token);
                return (
                  <div
                    key={i}
                    className="flex items-center gap-4 group p-3.5 rounded-xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/30 transition-all duration-500 shadow-lg ring-1 ring-white/5"
                  >
                    <div className="relative">
                      {color ? (
                        <div
                          className="w-10 h-10 rounded-lg border border-white/20 shadow-xl transition-transform group-hover:scale-110 duration-500"
                          style={{ 
                            backgroundColor: color,
                            boxShadow: `0 0 20px ${color}33, inset 0 1px 0 rgba(255,255,255,0.2)` 
                          }}
                        />
                      ) : (
                        <div className="w-10 h-10 rounded-lg border border-white/5 bg-zinc-800/40" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <p className="text-[11px] font-black text-zinc-200 uppercase tracking-widest truncate group-hover:text-white transition-colors">
                        {token.split(":")[0]}
                      </p>
                      <p className="text-[10px] font-mono text-zinc-500 mt-1 uppercase tracking-wider truncate">
                        {token.split(":")[1] ?? token}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Typography Scale */}
        {typography.length > 0 && (
          <div className="space-y-6">
            <div className="flex items-center gap-3 px-1">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,1)]" />
              <h3 className="text-[11px] font-black text-zinc-500 uppercase tracking-[0.3em]">Type Geometry</h3>
            </div>
            
            <div className="grid grid-cols-1 gap-2.5">
              {typography.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-4 group p-4 rounded-xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/30 transition-all duration-500 shadow-lg ring-1 ring-white/5"
                >
                  <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center">
                    <Type className="w-4 h-4 text-emerald-400 opacity-60 group-hover:opacity-100 transition-opacity" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-[13px] font-bold text-zinc-300 uppercase tracking-tight truncate group-hover:text-white transition-colors">
                      {token}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Spatial Tokens */}
        {spacing.length > 0 && (
          <div className="space-y-6">
            <div className="flex items-center gap-3 px-1">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,1)]" />
              <h3 className="text-[11px] font-black text-zinc-500 uppercase tracking-[0.3em]">Spatial Tokens</h3>
            </div>
            
            <div className="grid grid-cols-1 gap-2.5">
              {spacing.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-4 group p-4 rounded-xl border border-white/5 bg-zinc-900/40 hover:bg-zinc-900/60 hover:border-emerald-500/30 transition-all duration-500 shadow-lg ring-1 ring-white/5"
                >
                  <div className="w-8 h-8 rounded-lg bg-zinc-950 border border-white/5 flex items-center justify-center">
                    <Ruler className="w-3.5 h-3.5 text-zinc-600 group-hover:text-emerald-500 transition-colors" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-[12px] font-mono text-zinc-400 uppercase tracking-widest truncate group-hover:text-emerald-400 transition-colors">
                      {token}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
