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
    <div className="rounded-xl border border-slate-700/40 bg-slate-900/40 overflow-hidden">
      <div className="flex items-center gap-3 px-5 py-3.5 bg-slate-800/40 border-b border-slate-700/30">
        <div className="flex items-center justify-center w-7 h-7 rounded-md bg-pink-500/10 border border-pink-500/20">
          <Palette className="h-3.5 w-3.5 text-pink-400" />
        </div>
        <h3 className="text-sm font-semibold text-slate-100">Design Tokens</h3>
      </div>

      <div className="p-5 grid grid-cols-1 md:grid-cols-3 gap-5">

        {/* Colors */}
        {colors.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Palette className="h-3 w-3" />
              Colors ({colors.length})
            </p>
            <div className="space-y-2">
              {colors.map((token, i) => {
                const color = extractColor(token);
                return (
                  <div
                    key={i}
                    className="flex items-center gap-2.5 rounded-md bg-slate-800/50 border border-slate-700/30 px-3 py-2"
                  >
                    {color ? (
                      <div
                        className="w-5 h-5 rounded-md border border-slate-600/40 shrink-0"
                        style={{ backgroundColor: color }}
                      />
                    ) : (
                      <div className="w-5 h-5 rounded-md border border-slate-700/40 bg-slate-700/40 shrink-0" />
                    )}
                    <span className="text-xs text-slate-300 truncate">{token}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Typography */}
        {typography.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Type className="h-3 w-3" />
              Typography ({typography.length})
            </p>
            <div className="space-y-2">
              {typography.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-md bg-slate-800/50 border border-slate-700/30 px-3 py-2"
                >
                  <Type className="h-3.5 w-3.5 text-blue-400 shrink-0" />
                  <span className="text-xs text-slate-300 truncate">{token}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Spacing */}
        {spacing.length > 0 && (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3 flex items-center gap-1.5">
              <Ruler className="h-3 w-3" />
              Spacing ({spacing.length})
            </p>
            <div className="space-y-2">
              {spacing.map((token, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-md bg-slate-800/50 border border-slate-700/30 px-3 py-2"
                >
                  <Ruler className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                  <span className="text-xs text-slate-300 truncate">{token}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
