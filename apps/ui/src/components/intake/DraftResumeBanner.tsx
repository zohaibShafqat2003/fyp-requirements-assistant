"use client";

import { History, ArrowRight, X } from "lucide-react";

interface Props {
    draftAge?: string | null;
    onResume: () => void;
    onDismiss: () => void;
}

export function DraftResumeBanner({ draftAge, onResume, onDismiss }: Props) {
    return (
        <div className="mx-5 mt-3 rounded-xl border border-white/10 bg-white/5 backdrop-blur-md px-4 py-3 flex items-center justify-between gap-4 animate-in fade-in duration-300">
            <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg flex items-center justify-center bg-card border border-border-default/30 shrink-0">
                    <History className="w-4 h-4 text-text-3" />
                </div>
                <div>
                    <p className="text-sm font-semibold text-text-1">
                        Unsaved draft found
                        {draftAge && <span className="font-normal text-text-4 ml-1.5">· {draftAge}</span>}
                    </p>
                    <p className="text-[11px] mt-0.5 text-text-4">Resume where you left off, or start fresh.</p>
                </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
                <button type="button" onClick={onResume}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white bg-white/10 hover:bg-white/15 transition-colors cursor-pointer">
                    Resume <ArrowRight className="w-3 h-3" />
                </button>
                <button type="button" onClick={onDismiss}
                    className="w-7 h-7 rounded-lg flex items-center justify-center border border-border-default bg-chip text-text-4 hover:text-danger hover:border-danger/30 transition-all cursor-pointer">
                    <X className="w-3.5 h-3.5" />
                </button>
            </div>
        </div>
    );
}
