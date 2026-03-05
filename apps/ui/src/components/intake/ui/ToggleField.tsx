"use client";

interface Props {
    label: string;
    hint?: string;
    checked: boolean;
    onChange: (v: boolean) => void;
}

export function ToggleField({ label, hint, checked, onChange }: Props) {
    return (
        <div className="flex items-center justify-between py-3 px-4 rounded-lg border transition-colors"
            style={{ backgroundColor: "var(--input)", borderColor: "var(--border)" }}>
            <div>
                <p className="text-sm font-medium" style={{ color: "var(--text-1)" }}>{label}</p>
                {hint && <p className="text-[11px] mt-0.5" style={{ color: "var(--text-3)" }}>{hint}</p>}
            </div>
            <button
                type="button"
                role="switch"
                aria-checked={checked}
                onClick={() => onChange(!checked)}
                className="relative inline-flex h-6 w-11 shrink-0 rounded-full border transition-all duration-200"
                style={{
                    backgroundColor: checked ? "var(--accent-solid)" : "var(--chip)",
                    borderColor: checked ? "var(--chip-active-bd)" : "var(--border)",
                }}
            >
                <span
                    className={`absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow-md transition-transform duration-200 ${checked ? "translate-x-5" : "translate-x-0"
                        }`}
                />
            </button>
        </div>
    );
}
