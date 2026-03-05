import type {
  Brief,
  RichBrief,
  Session,
  BundleLinks,
  OkEnvelope
} from "@aimares/contracts";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {})
    }
  });

  const json = await res.json();

  if (!res.ok || json?.ok === false) {
    const msg = json?.error?.message || res.statusText;
    throw new Error(msg);
  }

  return json as T;
}

/**
 * startMafRun (V2)
 * ----------------
 * Calls POST /maf/hello with a RichBrief payload (V2 contract).
 * The backend derives the legacy brief internally for backward compat.
 * Returns { run_id, session_id } from the MAF pipeline.
 *
 * Phase 1: UI sends rich_brief only; backend derives legacy brief.
 * Phase 2: brief field will be deprecated server-side.
 */
export async function startMafRun(richBrief: RichBrief) {
  const resp = await request<OkEnvelope<{ run_id: string; session_id: string }>>(
    "/maf/hello",
    {
      method: "POST",
      body: JSON.stringify({ rich_brief: richBrief })
    }
  );
  return resp.data;
}

/**
 * startMafRunLegacy
 * -----------------
 * Legacy wrapper for callers that still use the old Brief shape.
 * @deprecated Use startMafRun with RichBrief instead.
 */
export async function startMafRunLegacy(brief: Brief) {
  const resp = await request<OkEnvelope<{ run_id: string; session_id: string }>>(
    "/maf/hello",
    {
      method: "POST",
      body: JSON.stringify({ brief })
    }
  );
  return resp.data;
}

export async function getSession(sessionId: string) {
  const resp = await request<OkEnvelope<Session>>(`/sessions/${sessionId}`, {
    method: "GET"
  });
  return resp.data;
}

export async function getBundleLinks(sessionId: string) {
  const resp = await request<OkEnvelope<BundleLinks>>(
    `/download/${sessionId}`,
    { method: "GET" }
  );
  return resp.data;
}
