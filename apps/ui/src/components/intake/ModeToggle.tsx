"use client";
// ModeToggle — Premium segmented control, Guided vs Expert

import { BookOpen, Code2 } from "lucide-react";
import { motion } from "framer-motion";

interface Props {
  mode:     "guided" | "expert";
  onChange: (mode: "guided" | "expert") => void;
}

const OPTIONS = [
  { value: "guided" as const, label: "Guided",  Icon: BookOpen },
  { value: "expert" as const, label: "Expert",   Icon: Code2   },
];

export function ModeToggle({ mode, onChange }: Props) {
  return (
    <div className="relative flex items-center rounded-lg p-0.5 gap-0.5 border border-border-default bg-chip">
      {OPTIONS.map(({ value, label, Icon }) => {
        const active = mode === value;
        return (
          <button
            key={value}
            type="button"
            onClick={() => onChange(value)}
            className="relative flex items-center gap-1.5 px-3.5 py-1.5 rounded-md text-sm font-semibold transition-all duration-200 cursor-pointer z-10"
            style={{ color: active ? "#fff" : "var(--text-4)" }}
          >
            {active && (
              <motion.span
                layoutId="mode-pill"
                className="absolute inset-0 rounded-md bg-accent-solid"
                style={{ boxShadow: "0 1px 8px var(--btn-glow)" }}
                transition={{ type: "spring", stiffness: 380, damping: 30 }}
              />
            )}
            <Icon className="w-4 h-4 relative z-10 shrink-0" />
            <span className="relative z-10 tracking-wide">{label}</span>
          </button>
        );
      })}
    </div>
  );
}
