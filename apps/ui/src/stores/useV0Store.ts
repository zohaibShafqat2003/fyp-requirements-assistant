import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";

export interface V0Job {
  id: string;
  status: "idle" | "generating" | "complete" | "error";
  demoUrl?: string;
  chatId?: string;
  error?: string;
  progress?: number;
}

interface V0State {
  v0ApiKey: string | null;
  jobs: Record<string, V0Job>;
  
  // Actions
  setV0ApiKey: (key: string | null) => void;
  setJob: (screenName: string, job: Partial<V0Job>) => void;
  getJob: (screenName: string) => V0Job;
  resetJobs: () => void;
}

export const useV0Store = create<V0State>()(
  persist(
    (set, get) => ({
      v0ApiKey: null,
      jobs: {},

      setV0ApiKey: (key) => set({ v0ApiKey: key }),

      setJob: (screenName, jobUpdate) => {
        const currentJob = get().jobs[screenName] || {
          id: "",
          status: "idle",
        };
        set((state) => ({
          jobs: {
            ...state.jobs,
            [screenName]: { ...currentJob, ...jobUpdate } as V0Job,
          },
        }));
      },

      getJob: (screenName) => {
        return get().jobs[screenName] || { id: "", status: "idle" };
      },

      resetJobs: () => set({ jobs: {} }),
    }),
    {
      name: "v0-storage",
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({ v0ApiKey: state.v0ApiKey }), // Only persist the API key
    }
  )
);
