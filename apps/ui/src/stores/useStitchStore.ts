import { create } from 'zustand';

type GenStatus = "idle" | "generating" | "complete" | "failed";

export interface StitchJobState {
  status: GenStatus;
  jobId: string | null;
  imgUrl: string | null;
  htmlUrl: string | null;
}

interface StitchStore {
  jobs: Record<string, StitchJobState>;
  setJobState: (screenName: string, state: Partial<StitchJobState>) => void;
  getJobState: (screenName: string) => StitchJobState;
  bulkSetGenerating: (screenNames: string[]) => void;
  getBulkProgress: (screenNames: string[]) => { done: number; total: number; active: number };
  pollActiveJobs: (apiBase: string) => Promise<void>;
}

const DEFAULT_JOB_STATE: StitchJobState = { status: "idle", jobId: null, imgUrl: null, htmlUrl: null };

export const useStitchStore = create<StitchStore>()((set, get) => ({
  jobs: {},

  setJobState: (screenName: string, state: Partial<StitchJobState>) =>
    set((prev: StitchStore) => ({
      jobs: {
        ...prev.jobs,
        [screenName]: {
          ...(prev.jobs[screenName] || DEFAULT_JOB_STATE),
          ...state,
        },
      },
    })),

  getJobState: (screenName: string) =>
    Object.hasOwn(get().jobs, screenName) ? get().jobs[screenName] : DEFAULT_JOB_STATE,

  bulkSetGenerating: (screenNames: string[]) =>
    set((prev: StitchStore) => {
      const updated: Record<string, StitchJobState> = { ...prev.jobs };
      for (const name of screenNames) {
        updated[name] = { 
          ...(prev.jobs[name] || DEFAULT_JOB_STATE), 
          status: "generating", 
          jobId: null,
          imgUrl: null,
          htmlUrl: null
        };
      }
      return { jobs: updated };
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
        const base = (apiBase ?? "").replace(/\/$/, "") || "http://localhost:8000";
        const res = await fetch(`${base}/api/stitch/screen-status?job_id=${state.jobId}`);
        if (!res.ok) return;
        
        const json = await res.json();
        if (json.status === "COMPLETE") {
           setJobState(screenName, { 
             imgUrl: json.screenshot_url, 
             htmlUrl: json.html_url,
             status: "complete" 
           });
        } else if (json.status === "FAILED") {
           setJobState(screenName, { status: "failed" });
        }
      } catch (err) {
        console.error(`Status check failed for ${screenName}:`, err);
      }
    }));
  },
}));
