import { create } from 'zustand';

type GenStatus = "idle" | "generating" | "complete" | "failed";

export interface StitchJobState {
  status: GenStatus;
  jobId: string | null;
  imgUrl: string | null;
}

interface StitchStore {
  jobs: Record<string, StitchJobState>;
  setJobState: (screenName: string, state: Partial<StitchJobState>) => void;
  getJobState: (screenName: string) => StitchJobState;
}

const DEFAULT_JOB_STATE: StitchJobState = { status: "idle", jobId: null, imgUrl: null };

export const useStitchStore = create<StitchStore>()((set, get) => ({
  jobs: {},
  setJobState: (screenName: string, state: Partial<StitchJobState>) => set((prev: StitchStore) => ({
    jobs: {
      ...prev.jobs,
      [screenName]: {
        ...(prev.jobs[screenName] || DEFAULT_JOB_STATE),
        ...state
      }
    }
  })),
  getJobState: (screenName: string) => Object.hasOwn(get().jobs, screenName) ? get().jobs[screenName] : DEFAULT_JOB_STATE
}));
