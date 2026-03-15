"use client";
// ModeToggle — switches between Guided wizard and Expert editor

interface Props {
  mode:     "guided" | "expert";
  onChange: (mode: "guided" | "expert") => void;
}

export function ModeToggle({ mode, onChange }: Props) {
  return (
    <div
      className="flex items-center rounded-full p-0.5 gap-0.5 border"
      style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)" }}
    >
      {(["guided", "expert"] as const).map(m => {
        const active = mode === m;
        return (
          <button
            key={m}
            type="button"
            onClick={() => onChange(m)}
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium transition-all"
            style={{
              backgroundColor: active ? "var(--accent-solid)" : "transparent",
              color:           active ? "#fff"               : "var(--text-3)",
              boxShadow:       active ? "0 1px 4px rgba(0,0,0,0.4)" : "none",
            }}
          >
            {m === "guided" ? "🧑‍🎓" : "👨‍💻"}
            <span>{m === "guided" ? "Guided" : "Expert"}</span>
          </button>
        );
      })}
    </div>
  );
}
