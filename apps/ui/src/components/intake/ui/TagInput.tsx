"use client";

import { useState, useRef } from "react";
import { X } from "lucide-react";

interface Props {
    tags: string[];
    onChange: (tags: string[]) => void;
    placeholder?: string;
    maxTags?: number;
}

export function TagInput({ tags, onChange, placeholder = "Type and press Enter…", maxTags }: Props) {
    const [input, setInput] = useState("");
    const inputRef = useRef<HTMLInputElement>(null);

    const add = (val: string) => {
        const t = val.trim();
        if (!t || tags.includes(t)) return;
        if (maxTags && tags.length >= maxTags) return;
        onChange([...tags, t]);
        setInput("");
    };
    const remove = (tag: string) => onChange(tags.filter(t => t !== tag));

    return (
        <div
            className="min-h-[44px] flex flex-wrap gap-1.5 p-2.5 rounded-lg border transition-all cursor-text"
            style={{ backgroundColor: "var(--input)", borderColor: "var(--border)" }}
            onClick={() => inputRef.current?.focus()}
        >
            {tags.map(tag => (
                <span key={tag} className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-base border"
                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                    {tag}
                    <button type="button" onClick={e => { e.stopPropagation(); remove(tag); }}
                        className="transition-colors" style={{ color: "var(--text-3)" }}>
                        <X className="w-3 h-3" />
                    </button>
                </span>
            ))}
            <input
                ref={inputRef}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={e => {
                    if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(input); }
                    if (e.key === "Backspace" && !input && tags.length) remove(tags[tags.length - 1]);
                }}
                placeholder={tags.length === 0 ? placeholder : ""}
                className="flex-1 min-w-[120px] bg-transparent border-none outline-none text-base"
                style={{ color: "var(--text-1)" }}
            />
        </div>
    );
}
