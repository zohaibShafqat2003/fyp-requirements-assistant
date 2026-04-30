// apps/ui/src/lib/api/blueprint.ts

import type { RunMeta } from "@/types/blueprint";
import { API_ROUTES, withApiBase } from "@/lib/api/routes";

type ArtifactUrlFile = {
  name?: unknown;
  kind?: unknown;
  url?: unknown;
};

function asString(value: unknown): string | null {
  const text = typeof value === "string" ? value.trim() : "";
  return text ? text : null;
}

export function parseArtifactUrlResponse(payload: unknown): Record<string, string> {
  const byFilename: Record<string, string> = {};
  const byKind: Record<string, string> = {};

  const json = (payload ?? {}) as Record<string, unknown>;
  const data = (json.data ?? json) as Record<string, unknown>;
  const files = Array.isArray(data.files) ? (data.files as ArtifactUrlFile[]) : null;

  if (files) {
    for (const file of files) {
      const url = asString(file?.url);
      if (!url) continue;

      const name = asString(file?.name);
      if (name) byFilename[name] = url;

      const kind = asString(file?.kind);
      if (kind) byKind[kind] = url;
    }

    return {
      ...byKind,
      ...byFilename,
    };
  }

  // Legacy compatibility: direct { key: url } map
  for (const [key, value] of Object.entries(json)) {
    const mapUrl = asString(value);
    if (mapUrl) byFilename[key] = mapUrl;
  }
  return byFilename;
}

/**
 * Fetch basic run metadata.
 * Endpoint: GET /runs/{run_id}
 * Returns: RunMeta shape
 */
export async function fetchRunMeta(
  apiBase: string,
  runId: string
): Promise<RunMeta> {
  const res = await fetch(withApiBase(apiBase, API_ROUTES.runs.meta(runId)));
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
  const res = await fetch(withApiBase(apiBase, API_ROUTES.maf.composeState(runId)));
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
  const res = await fetch(withApiBase(apiBase, API_ROUTES.maf.download(runId)));
  if (!res.ok) return {};
  const json = await res.json();
  return parseArtifactUrlResponse(json);
}
