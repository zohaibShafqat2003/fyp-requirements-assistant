"use client";

import type { SectionScore } from "@/lib/intake/coverageScore";

interface Props { score: number; sections: SectionScore[]; }

const R = 36;
const CIRC = 2 * Math.PI * R;

export function CoverageMeter({ score, sections }: Props) {
    const pct = Math.min(100, Math.max(0, score));
    const dash = (pct / 100) * CIRC;
    const color = pct >= 70 ? "var(--success)" : pct >= 40 ? "var(--warning)" : "var(--danger)";

    return (
        <div className="space-y-4">
            <div className="flex items-center gap-4">
                <svg width="84" height="84" viewBox="0 0 88 88" className="shrink-0">
                    <circle cx="44" cy="44" r={R} fill="none" stroke="var(--bar-track)" strokeWidth="8" />
                    <circle cx="44" cy="44" r={R} fill="none" stroke={color} strokeWidth="8"
                        strokeDasharray={`${dash} ${CIRC - dash}`} strokeLinecap="round"
                        transform="rotate(-90 44 44)"
                        style={{ transition: "stroke-dasharray 0.5s ease, stroke 0.4s ease" }} />
                    <text x="44" y="44" textAnchor="middle" dominantBaseline="central"
                        style={{ fontSize: "15px", fontWeight: 700, fill: "var(--text-1)" }}>{pct}%</text>
                </svg>
                <div>
                    <p className="text-sm font-semibold" style={{ color: "var(--text-1)" }}>Coverage Score</p>
                    <p className="text-xs mt-0.5" style={{ color: "var(--text-3)" }}>
                        {pct >= 70 ? "✓ Good coverage" : pct >= 40 ? "⚠ Fill more sections" : "Low — many fields missing"}
                    </p>
                </div>
            </div>
            <div className="space-y-2">
                {sections.map(sec => (
                    <div key={sec.label}>
                        <div className="flex justify-between text-[11px] mb-1">
                            <span style={{ color: "var(--text-3)" }}>{sec.label}</span>
                            <span style={{ color: sec.pct === 100 ? "var(--success)" : "var(--text-3)", fontWeight: sec.pct === 100 ? 600 : 400 }}>{sec.pct}%</span>
                        </div>
                        <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: "var(--bar-track)" }}>
                            <div className="h-full rounded-full transition-all duration-500"
                                style={{
                                    width: `${sec.pct}%`,
                                    backgroundColor: sec.pct === 100 ? "var(--success)" : sec.pct > 50 ? "var(--accent)" : "var(--warning)",
                                }} />
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}
