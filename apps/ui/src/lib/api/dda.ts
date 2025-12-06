/**
 * DDA API Client
 * 
 * Helper functions for calling L1 DDA endpoints.
 */

import type { DDAPreviewData, Envelope } from "@/types/ddaPreview";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export interface BriefInputPayload {
  title: string;
  scope: string;
  constraints?: string[];
  domain_hint?: string | null;
}

/**
 * Fetch DDA preview for a session.
 * 
 * Calls POST /sessions/{sessionId}/preview-dda
 */
export async function fetchDDAPreview(
  sessionId: string,
  brief: BriefInputPayload
): Promise<DDAPreviewData> {
  const res = await fetch(
    `${API_BASE_URL}/sessions/${encodeURIComponent(sessionId)}/preview-dda`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ brief }),
    }
  );

  if (!res.ok) {
    throw new Error(`HTTP error ${res.status}`);
  }

  const json = (await res.json()) as Envelope<DDAPreviewData>;

  if (!json.ok || !json.data) {
    throw new Error(json.error?.message ?? "Unknown DDA preview error");
  }

  return json.data;
}

