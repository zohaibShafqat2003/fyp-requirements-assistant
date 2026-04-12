import { useEffect, useRef } from "react";
import { useStitchStore } from "@/stores/useStitchStore";

/**
 * A global background observer that polls for active Stitch generation jobs.
 * This should be mounted at a high level (e.g. UIUXPanel or BlueprintClient)
 * to ensure that bulk generations (30+ screens) are tracked even if the
 * individual screen cards are not mounted.
 */
export function useStitchPolling(apiBase: string, intervalMs: number = 3000) {
  const pollActiveJobs = useStitchStore((state) => state.pollActiveJobs);
  const jobs = useStitchStore((state) => state.jobs);
  
  // Track if we have any active jobs to poll
  const hasActiveJobs = Object.values(jobs).some((job) => job.status === "generating");
  
  useEffect(() => {
    if (!hasActiveJobs) return;
    
    // Initial poll
    void pollActiveJobs(apiBase).catch(() => undefined);
    
    const interval = setInterval(() => {
      void pollActiveJobs(apiBase).catch(() => undefined);
    }, intervalMs);
    
    return () => clearInterval(interval);
  }, [hasActiveJobs, pollActiveJobs, intervalMs, apiBase]);
}
