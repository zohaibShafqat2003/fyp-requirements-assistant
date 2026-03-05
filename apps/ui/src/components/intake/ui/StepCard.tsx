"use client";

interface Props {
    title: string;
    hint?: string;
    children: React.ReactNode;
    className?: string;
    /** Accent left-border variant — use for the primary card on each step */
    accent?: boolean;
}

export function StepCard({ title, hint, children, className = "", accent = false }: Props) {
    return (
        <div
            className={`rounded-xl p-5 space-y-5 transition-colors duration-200 overflow-hidden relative ${className}`}
            style={{
                backgroundColor: "var(--card)",
                border: `1px solid ${accent ? "var(--accent)" : "var(--border)"}`,
                boxShadow: accent ? "0 0 0 1px var(--accent-bg)" : undefined,
            }}>
            {/* Subtle accent left bar */}
            {accent && (
                <div className="absolute left-0 top-4 bottom-4 w-[3px] rounded-r-full"
                    style={{ backgroundColor: "var(--accent-solid)" }} />
            )}
            <div>
                <h3 className="text-sm font-semibold tracking-tight" style={{ color: "var(--text-1)" }}>{title}</h3>
                {hint && (
                    <p className="text-[11px] mt-1 leading-relaxed" style={{ color: "var(--text-4)" }}>{hint}</p>
                )}
            </div>
            {children}
        </div>
    );
}

interface FieldProps {
    label: string;
    hint?: string;
    required?: boolean;
    children: React.ReactNode;
}

export function FieldGroup({ label, hint, required, children }: FieldProps) {
    return (
        <div className="space-y-1.5">
            <label className="flex items-center gap-1 text-xs font-semibold" style={{ color: "var(--text-2)" }}>
                {label}
                {required && <span style={{ color: "var(--danger)" }}>*</span>}
            </label>
            {hint && (
                <p className="text-[11px] leading-relaxed" style={{ color: "var(--text-4)" }}>{hint}</p>
            )}
            {children}
        </div>
    );
}
