// apps/ui/src/lib/api/blueprint.ts

import type { RunMeta } from "@/types/blueprint";

/**
 * Fetch basic run metadata.
 * Endpoint: GET /runs/{run_id}
 * Returns: RunMeta shape
 */
export async function fetchRunMeta(
  apiBase: string,
  runId: string
): Promise<RunMeta> {
  const res = await fetch(`${apiBase}/runs/${runId}`);
  if (!res.ok) throw new Error(`fetchRunMeta failed: ${res.status}`);
  const json = await res.json();
  // The endpoint may wrap in { data: ... } — unwrap if needed
  return (json?.data ?? json) as RunMeta;
}

/**
 * Fetch full pipeline state at the Compose checkpoint.
 * Endpoint: GET /maf/debug/state/{run_id}/Compose
 * Returns: raw RunState JSON — we extract fields in the hook.
 */
export async function fetchComposeState(
  apiBase: string,
  runId: string
): Promise<Record<string, unknown>> {
  const res = await fetch(`${apiBase}/maf/debug/state/${runId}/Compose`);
  if (!res.ok) throw new Error(`fetchComposeState failed: ${res.status}`);
  const json = await res.json();
  // Response shape: OkEnvelope → { ok, data: { run_id, node_id, state: { stories, uiux_pack, ... } } }
  // Unwrap the outer envelope first, then extract the nested state object.
  const inner = json?.data ?? json;          // { run_id, node_id, idx, state: {...} }
  return (inner?.state ?? inner) as Record<string, unknown>;
}

/**
 * Fetch signed artifact download URLs for a completed run.
 * Endpoint: GET /maf/download/{run_id}
 * Returns: { [filename]: signed_url } map
 */
export async function fetchArtifactUrls(
  apiBase: string,
  runId: string
): Promise<Record<string, string>> {
  const res = await fetch(`${apiBase}/maf/download/${runId}`);
  if (!res.ok) return {};
  return res.json() as Promise<Record<string, string>>;
}
