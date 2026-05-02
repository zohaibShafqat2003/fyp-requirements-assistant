export const API_ROUTES = {
  runs: {
    meta: (runId: string) => `/runs/${runId}`,
    artifacts: (runId: string) => `/runs/${runId}/artifacts`,
    trace: (runId: string) => `/runs/${runId}/trace`,
  },
  trace: {
    stream: (sessionId: string) => `/trace/${sessionId}/stream`,
  },
  maf: {
    checkpoints: (runId: string) => `/maf/checkpoints/${runId}`,
    debugState: (runId: string, nodeId: string) => `/maf/debug/state/${runId}/${nodeId}`,
    debugDiff: (runId: string, nodeId: string) => `/maf/debug/diff/${runId}/${nodeId}`,
    debugRag: (runId: string, nodeId: string) => `/maf/debug/rag/${runId}/${nodeId}`,
    debugStream: (runId: string) => `/maf/debug/stream/${runId}`,
    composeState: (runId: string) => `/maf/debug/state/${runId}/Compose`,
    download: (runId: string) => `/maf/download/${runId}`,
    bundle: (runId: string) => `/maf/bundle/${runId}`,
    artifact: (runId: string, filename: string) =>
      `/maf/artifacts/${runId}/${encodeURIComponent(filename)}`,
  },
} as const;

export function withApiBase(apiBase: string, path: string): string {
  const base = apiBase.trim().replace(/\/+$/, "");
  if (/^https?:\/\//i.test(path)) return path;
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${base}${normalizedPath}`;
}
