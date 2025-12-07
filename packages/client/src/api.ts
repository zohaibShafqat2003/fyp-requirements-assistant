import type {
  BriefInput,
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

export async function createSession(brief: BriefInput) {
  const resp = await request<OkEnvelope<Session>>("/sessions/", {
    method: "POST",
    body: JSON.stringify(brief)
  });
  return resp.data;
}

export async function getSession(sessionId: string) {
  const resp = await request<OkEnvelope<Session>>(`/sessions/${sessionId}`, {
    method: "GET"
  });
  return resp.data;
}

export async function startRun(sessionId: string, brief: BriefInput) {
  const resp = await request<OkEnvelope<Record<string, unknown>>>(
    `/crew/run/${sessionId}`,
    {
      method: "POST",
      body: JSON.stringify(brief)
    }
  );
  return resp.data;
}

export async function getBundleLinks(sessionId: string) {
  const resp = await request<OkEnvelope<BundleLinks>>(
    `/download/${sessionId}`,
    { method: "GET" }
  );
  return resp.data;
}
