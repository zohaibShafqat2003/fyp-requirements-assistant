"use client";

interface Props {
    options: { value: string; label: string }[];
    selected: string[];
    onChange: (next: string[]) => void;
    max?: number;
    className?: string;
}

export function MultiSelectChips({ options, selected, onChange, max, className = "" }: Props) {
    const toggle = (val: string) => {
        if (selected.includes(val)) onChange(selected.filter(s => s !== val));
        else if (!max || selected.length < max) onChange([...selected, val]);
    };

    return (
        <div className={`flex flex-wrap gap-2 ${className}`}>
            {options.map(({ value, label }) => {
                const active = selected.includes(value);
                const maxed = !active && max !== undefined && selected.length >= max;
                return (
                    <button
                        key={value}
                        type="button"
                        onClick={() => toggle(value)}
                        disabled={maxed}
                        className="px-3.5 py-1.5 rounded-lg text-base font-medium border transition-all select-none"
                        style={active
                            ? { backgroundColor: "var(--chip-active-bg)", borderColor: "var(--chip-active-bd)", color: "#fff", boxShadow: `0 0 12px var(--btn-glow)` }
                            : maxed
                                ? { backgroundColor: "var(--card)", borderColor: "var(--border)", color: "var(--text-5)", cursor: "not-allowed" }
                                : { backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)", cursor: "pointer" }
                        }
                    >
                        {label}
                    </button>
                );
            })}
        </div>
    );
}
