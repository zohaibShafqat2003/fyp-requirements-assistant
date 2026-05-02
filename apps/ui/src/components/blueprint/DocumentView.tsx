// apps/ui/src/components/blueprint/DocumentView.tsx
"use client";

import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { FileText, AlertCircle, Loader2 } from "lucide-react";
import type { ArtifactRef } from "@/types/blueprint";

interface DocumentViewProps {
  artifacts: ArtifactRef[];
}

export function DocumentView({ artifacts }: DocumentViewProps) {
  const [content, setContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const srsArtifact = artifacts.find((a) => a.kind === "srs_md");

  useEffect(() => {
    if (!srsArtifact?.url) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setFetchError(null);

    fetch(srsArtifact.url)
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.text();
      })
      .then((text) => {
        setContent(text);
        setLoading(false);
      })
      .catch((err: unknown) => {
        setFetchError(err instanceof Error ? err.message : "Failed to load document");
        setLoading(false);
      });
  }, [srsArtifact?.url]);

  // ── No artifact ───────────────────────────────────────────────────────────
  if (!srsArtifact) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3 text-slate-500">
        <FileText className="h-10 w-10 opacity-40" />
        <p className="text-[10px] font-medium">No SRS document generated yet</p>
        <p className="text-[8px] text-slate-600">
          The <code className="font-mono text-slate-400">srs_md</code> artifact was not found for this run.
        </p>
      </div>
    );
  }

  // ── Loading ───────────────────────────────────────────────────────────────
  if (loading) {
    return (
      <div className="flex items-center justify-center h-full gap-2 text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin" />
        <span className="text-[10px]">Loading document…</span>
      </div>
    );
  }

  // ── Error ─────────────────────────────────────────────────────────────────
  if (fetchError || !content) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3 text-red-400">
        <AlertCircle className="h-8 w-8" />
        <p className="text-[10px] font-medium">Failed to load document</p>
        <p className="text-[8px] text-red-300/70">{fetchError ?? "No content returned"}</p>
      </div>
    );
  }

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="h-full overflow-y-auto bg-slate-950">
      <div className="mx-auto max-w-4xl px-8 py-10">
        <article className="prose prose-invert prose-slate max-w-none
          prose-headings:font-semibold prose-headings:text-slate-100
          prose-p:text-slate-300 prose-p:leading-relaxed
          prose-li:text-slate-300
          prose-code:text-indigo-300 prose-code:bg-slate-800/60 prose-code:px-1 prose-code:py-0.5 prose-code:rounded
          prose-pre:bg-slate-800/80 prose-pre:border prose-pre:border-slate-700
          prose-blockquote:border-indigo-500 prose-blockquote:text-slate-400
          prose-a:text-indigo-400 prose-a:no-underline hover:prose-a:underline
          prose-hr:border-slate-700
          prose-th:text-slate-200 prose-td:text-slate-300">
          <Markdown>{content}</Markdown>
        </article>
      </div>
    </div>
  );
}
