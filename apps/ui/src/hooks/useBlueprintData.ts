// apps/ui/src/hooks/useBlueprintData.ts
"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import type { ArtifactRef, BlueprintData, RunMeta } from "@/types/blueprint";
import {
  fetchRunMeta,
  fetchComposeState,
  fetchArtifactUrls,
} from "@/lib/api/blueprint";

interface UseBlueprintDataReturn {
  data: BlueprintData | null;
  isLoading: boolean;
  error: string | null;
  /** Reflects the latest known run status — available even while data is null */
  runStatus: RunMeta["status"] | null;
  refetch: () => void;
}

export function mapArtifactsWithUrls(
  rawArtifacts: Record<string, unknown>[],
  artifactUrls: Record<string, string>
): ArtifactRef[] {
  return rawArtifacts.map((a) => {
    const filename =
      (a as { filename?: string }).filename ??
      (a as { name?: string }).name ??
      "";
    const kind = (a as { kind?: string }).kind ?? "";
    const sha256 = String((a as { sha256?: unknown }).sha256 ?? "");
    const size_bytes = Number((a as { size_bytes?: unknown }).size_bytes ?? 0);
    return {
      ...(a as object),
      kind,
      filename,
      sha256,
      size_bytes,
      url: artifactUrls[filename] ?? artifactUrls[kind] ?? undefined,
    } as ArtifactRef;
  });
}

export function useBlueprintData(
  // URL [id] segment is the run_id (RunDB primary key).
  // The wizard navigates to /run/${run_id} after POST /maf/hello.
  runId: string,
  apiBase: string
): UseBlueprintDataReturn {
  const [data, setData] = useState<BlueprintData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runStatus, setRunStatus] = useState<RunMeta["status"] | null>(null);
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const load = useCallback(async () => {
    // Clear any pending poll timer on re-entry (e.g. manual refetch)
    if (pollRef.current) { clearTimeout(pollRef.current); pollRef.current = null; }
    setIsLoading(true);
    setError(null);

    try {
      // Step 1: fetch run metadata to check current status
      const meta = await fetchRunMeta(apiBase, runId);
      setRunStatus(meta.status);

      // If run is still in progress, don't attempt to read the Compose
      // checkpoint (it doesn't exist yet). Schedule a retry and return early
      // so the caller can render <PipelineView> in the meantime.
      if (meta.status === "pending" || meta.status === "running") {
        pollRef.current = setTimeout(load, 3000);
        return; // isLoading stays true — PipelineView is shown
      }

      // Step 2: run complete (or errored) — load blueprint data
      const state = await fetchComposeState(apiBase, runId);

      // Step 3: Fetch artifact download URLs (non-critical — fail silently)
      const artifactUrls = await fetchArtifactUrls(apiBase, runId).catch(
        () => ({}) as Record<string, string>
      );

      // Extract raw artifacts array and attach signed URLs
      const rawArtifacts =
        (state.artifacts as Record<string, unknown>[] | undefined) ?? [];
      if (rawArtifacts.length > 0 && Object.keys(artifactUrls).length === 0) {
        console.warn(
          "[Blueprint] Artifact metadata loaded, but no downloadable URLs were returned.",
          { runId, artifactCount: rawArtifacts.length }
        );
      }
      const artifacts = mapArtifactsWithUrls(rawArtifacts, artifactUrls);

      setData({
        meta,
        stories: (state.stories as BlueprintData["stories"]) ?? [],
        uiuxPack:
          (state.uiux_pack as BlueprintData["uiuxPack"]) ?? null,
        devPlan:
          (state.dev_plan as BlueprintData["devPlan"]) ?? null,
        qualityReport:
          (state.quality_report as BlueprintData["qualityReport"]) ?? null,
        gapReport:
          (state.gap_report as BlueprintData["gapReport"]) ?? null,
        artifacts,
        loopHistory:
          (state.loop_history as BlueprintData["loopHistory"]) ?? [],
        qualityScore:
          typeof state.quality_score === "number"
            ? state.quality_score
            : null,
        coverageAdjustedScore:
          typeof state.coverage_adjusted_score === "number"
            ? state.coverage_adjusted_score
            : (typeof state.quality_score === "number" ? state.quality_score : null),
        iterNo:
          typeof state.iter_no === "number" ? state.iter_no : 1,
        brief:
          (state.brief as Record<string, unknown> | null) ?? null,
      });
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Unknown error loading blueprint data"
      );
    } finally {
      // Only clear isLoading when we actually finished (not when we scheduled a poll)
      if (!pollRef.current) setIsLoading(false);
    }
  }, [runId, apiBase]);

  useEffect(() => {
    load();
    return () => { if (pollRef.current) { clearTimeout(pollRef.current); pollRef.current = null; } };
  }, [load]);

  return { data, isLoading, error, runStatus, refetch: load };
}
