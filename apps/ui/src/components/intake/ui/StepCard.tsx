"use client";

interface Props {
    title: string;
    hint?: string;
    children: React.ReactNode;
    className?: string;
}

export function StepCard({ title, hint, children, className = "" }: Props) {
    return (
        <div className={`rounded-xl p-6 space-y-5 transition-colors duration-200 ${className}`}
            style={{ backgroundColor: "var(--card)", border: "1px solid var(--border)" }}>
            <div>
                <h3 className="text-base font-semibold tracking-tight" style={{ color: "var(--text-1)" }}>{title}</h3>
                {hint && <p className="text-xs mt-1.5 leading-relaxed" style={{ color: "var(--text-3)" }}>{hint}</p>}
            </div>
            {children}
        </div>
    );
}

interface FieldProps {
    label: string;
    hint?: string;
    children: React.ReactNode;
}

export function FieldGroup({ label, hint, children }: FieldProps) {
    return (
        <div className="space-y-2">
            <label className="block text-sm font-medium" style={{ color: "var(--text-2)" }}>{label}</label>
            {hint && <p className="text-[11px] -mt-1 leading-relaxed" style={{ color: "var(--text-3)" }}>{hint}</p>}
            {children}
        </div>
    );
}
