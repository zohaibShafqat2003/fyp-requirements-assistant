import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';

type GenStatus = "idle" | "generating" | "complete" | "failed";

export interface StitchJobState {
  status: GenStatus;
  jobId: string | null;
  imgUrl: string | null;
  htmlUrl: string | null;
  statusMessage?: string | null;
  updatedAt?: number;
}

interface StitchStore {
  activeRunId: string | null;
  jobsByRun: Record<string, Record<string, StitchJobState>>;
  jobs: Record<string, StitchJobState>;
  setActiveRun: (runId: string) => void;
  setJobState: (screenName: string, state: Partial<StitchJobState>) => void;
  getJobState: (screenName: string) => StitchJobState;
  clearJobs: () => void;
  bulkSetGenerating: (screenNames: string[]) => void;
  getBulkProgress: (screenNames: string[]) => { done: number; total: number; active: number };
  pollActiveJobs: (apiBase: string) => Promise<void>;
}

const DEFAULT_JOB_STATE: StitchJobState = {
  status: "idle",
  jobId: null,
  imgUrl: null,
  htmlUrl: null,
  statusMessage: null,
  updatedAt: 0,
};

function normalizeApiBase(apiBase?: string): string {
  const raw = (apiBase ?? "").trim();
  if (!raw) return "http://localhost:8000";
  if (raw.startsWith("http://") || raw.startsWith("https://")) {
    return raw.replace(/\/$/, "");
  }
  if (typeof window !== "undefined") {
    return new URL(raw, window.location.origin).toString().replace(/\/$/, "");
  }
  return raw.replace(/\/$/, "");
}

export const useStitchStore = create<StitchStore>()(
  persist(
    (set, get) => ({
      activeRunId: null,
      jobsByRun: {},
      jobs: {},

      setActiveRun: (runId: string) =>
        set((prev: StitchStore) => ({
          activeRunId: runId,
          jobs: prev.jobsByRun[runId] ?? {},
        })),

      setJobState: (screenName: string, state: Partial<StitchJobState>) =>
        set((prev: StitchStore) => {
          const nextJob = {
            ...(prev.jobs[screenName] || DEFAULT_JOB_STATE),
            ...state,
            updatedAt: Date.now(),
          };

          const nextJobs = {
            ...prev.jobs,
            [screenName]: nextJob,
          };

          if (!prev.activeRunId) {
            return { jobs: nextJobs };
          }

          return {
            jobs: nextJobs,
            jobsByRun: {
              ...prev.jobsByRun,
              [prev.activeRunId]: nextJobs,
            },
          };
        }),

      getJobState: (screenName: string) =>
        Object.hasOwn(get().jobs, screenName) ? get().jobs[screenName] : DEFAULT_JOB_STATE,

      clearJobs: () =>
        set((prev: StitchStore) => {
          if (!prev.activeRunId) return { jobs: {} };
          const nextByRun = { ...prev.jobsByRun };
          nextByRun[prev.activeRunId] = {};
          return { jobs: {}, jobsByRun: nextByRun };
        }),

      bulkSetGenerating: (screenNames: string[]) =>
        set((prev: StitchStore) => {
          const updated: Record<string, StitchJobState> = { ...prev.jobs };
          for (const name of screenNames) {
            updated[name] = {
              ...(prev.jobs[name] || DEFAULT_JOB_STATE),
              status: "generating",
              jobId: null,
              imgUrl: null,
              htmlUrl: null,
              statusMessage: "Queued for generation",
              updatedAt: Date.now(),
            };
          }

          if (!prev.activeRunId) return { jobs: updated };

          return {
            jobs: updated,
            jobsByRun: {
              ...prev.jobsByRun,
              [prev.activeRunId]: updated,
            },
          };
        }),

      getBulkProgress: (screenNames: string[]) => {
        const jobs = get().jobs;
        let done = 0;
        let active = 0;
        for (const name of screenNames) {
          const s = jobs[name]?.status ?? "idle";
          if (s === "complete" || s === "failed") done++;
          if (s === "generating") active++;
        }
        return { done, total: screenNames.length, active };
      },

      pollActiveJobs: async (apiBase: string) => {
        const { jobs, setJobState } = get();
        const activeJobs = Object.entries(jobs).filter(([_, state]) => state.status === "generating" && state.jobId);

        if (activeJobs.length === 0) return;

        await Promise.all(activeJobs.map(async ([screenName, state]) => {
          try {
            const base = normalizeApiBase(apiBase);
            const jobId = encodeURIComponent(state.jobId!);
            const res = await fetch(`${base}/api/stitch/screen-status?job_id=${jobId}`);
            if (!res.ok) {
              setJobState(screenName, { statusMessage: `Status check failed (${res.status})` });
              return;
            }

            const json = await res.json();
            if (json.status === "COMPLETE") {
              setJobState(screenName, {
                imgUrl: json.screenshot_url,
                htmlUrl: json.html_url,
                status: "complete",
                statusMessage: json.status_message ?? "Generation completed",
              });
            } else if (json.status === "FAILED") {
              setJobState(screenName, {
                status: "failed",
                statusMessage: json.status_message ?? "Generation failed",
              });
            } else if (json.status === "RETRYING") {
              setJobState(screenName, { statusMessage: json.status_message ?? "Retrying" });
            }
          } catch (err) {
            const msg = err instanceof Error ? err.message : "Network error while checking status";
            setJobState(screenName, { statusMessage: msg });
          }
        }));
      },
    }),
    {
      name: 'stitch-store-v1',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        activeRunId: state.activeRunId,
        jobsByRun: state.jobsByRun,
      }),
    },
  ),
);
