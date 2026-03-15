"use client";

interface Props {
    draftAge?: string | null;
    onResume: () => void;
    onDismiss: () => void;
}

export function DraftResumeBanner({ draftAge, onResume, onDismiss }: Props) {
    return (
        <div className="mx-6 mt-4 rounded-xl border px-4 py-3 flex items-center justify-between gap-4 animate-in fade-in duration-300"
            style={{ backgroundColor: "var(--accent-bg)", borderColor: "var(--accent)" }}>
            <div className="flex items-center gap-3">
                <span className="text-lg">✏️</span>
                <div>
                    <p className="text-sm font-medium" style={{ color: "var(--text-1)" }}>
                        You have an unsaved draft
                        {draftAge && <span className="font-normal" style={{ color: "var(--text-3)" }}> · {draftAge}</span>}
                    </p>
                    <p className="text-xs mt-0.5" style={{ color: "var(--text-3)" }}>Resume where you left off, or start fresh.</p>
                </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
                <button type="button" onClick={onResume}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white transition-colors"
                    style={{ backgroundColor: "var(--accent-solid)" }}>
                    Resume Draft
                </button>
                <button type="button" onClick={onDismiss}
                    className="px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors"
                    style={{ backgroundColor: "var(--chip)", borderColor: "var(--border)", color: "var(--text-2)" }}>
                    Start Fresh
                </button>
            </div>
        </div>
    );
}
