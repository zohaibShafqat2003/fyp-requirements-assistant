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
    <div className="rounded-xl border border-white/5 bg-zinc-900/40 overflow-hidden shadow-sm">
      <div className="flex items-center gap-3 px-6 py-4 bg-zinc-900/40 border-b border-white/5">
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_0_8px_rgba(59,130,246,0.2)]">
          <Palette className="h-4 w-4 text-blue-400 drop-shadow-[0_0_8px_rgba(59,130,246,0.5)]" />
        </div>
        <h3 className="text-[13px] font-bold text-zinc-100 uppercase tracking-widest">Design Tokens</h3>
      </div>

      <div className="p-6 grid grid-cols-1 md:grid-cols-3 gap-6">

        {/* Colors */}
        {colors.length > 0 && (
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5 flex items-center gap-2">
              <Palette className="h-3.5 w-3.5 text-blue-400" />
              Color Palette ({colors.length})
            </p>
            <div className="space-y-2.5">
              {colors.map((token, i) => {
                const color = extractColor(token);
                return (
                  <div
                    key={i}
                    className="flex items-center gap-3 rounded-lg bg-zinc-900/50 border border-white/5 px-3.5 py-2.5 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]"
                  >
                    {color ? (
                      <div
                        className="w-5 h-5 rounded-md border border-white/10 shrink-0 shadow-inner"
                        style={{ backgroundColor: color }}
                      />
                    ) : (
                      <div className="w-5 h-5 rounded-md border border-white/5 bg-zinc-800/40 shrink-0" />
                    )}
                    <span className="text-[12px] font-mono tracking-wide text-zinc-300 truncate">{token}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Typography */}
        {typography.length > 0 && (
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5 flex items-center gap-2">
              <Type className="h-3.5 w-3.5 text-blue-400" />
              Typography ({typography.length})
            </p>
            <div className="space-y-2.5">
              {typography.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 rounded-lg bg-zinc-900/50 border border-white/5 px-3.5 py-2.5 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]"
                >
                  <Type className="h-4 w-4 text-blue-400 opacity-60 shrink-0" />
                  <span className="text-[12px] font-medium text-zinc-300 truncate">{token}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Spacing */}
        {spacing.length > 0 && (
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500 mb-3.5 flex items-center gap-2">
              <Ruler className="h-3.5 w-3.5 text-blue-400" />
              Spacing ({spacing.length})
            </p>
            <div className="space-y-2.5">
              {spacing.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 rounded-lg bg-zinc-900/50 border border-white/5 px-3.5 py-2.5 shadow-[inset_1px_1px_2px_rgba(255,255,255,0.02)]"
                >
                  <Ruler className="h-4 w-4 text-blue-400 opacity-60 shrink-0" />
                  <span className="text-[12px] font-mono tracking-wider text-zinc-300 truncate">{token}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
