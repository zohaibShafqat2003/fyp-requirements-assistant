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
            className={`rounded-xl p-5 space-y-4 transition-all duration-200 overflow-hidden relative border ${
              accent
                ? "bg-card border-accent/40 ring-1 ring-accent/10"
                : "bg-page/40 border-border-default/40 hover:border-border-default/70"
            } ${className}`}
            style={accent ? { boxShadow: "0 0 24px rgba(88,166,255,0.05), inset 0 1px 0 rgba(255,255,255,0.03)" } : undefined}
        >
            {/* Accent left bar */}
            {accent && (
                <div className="absolute left-0 top-3 bottom-3 w-[3px] rounded-r-full bg-accent-solid"
                  style={{ boxShadow: "2px 0 8px var(--btn-glow)" }} />
            )}
            <div>
                <h3 className="text-sm font-semibold text-text-1 tracking-tight">{title}</h3>
                {hint && (
                    <p className="text-[11px] mt-1 leading-relaxed text-text-4">{hint}</p>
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
            <label className="flex items-center gap-1 text-xs font-semibold tracking-wide uppercase text-text-3">
                {label}
                {required && <span className="text-danger normal-case">*</span>}
            </label>
            {hint && (
                <p className="text-[11px] leading-relaxed text-text-5">{hint}</p>
            )}
            {children}
        </div>
    );
}
