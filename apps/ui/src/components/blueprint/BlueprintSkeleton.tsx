// apps/ui/src/components/blueprint/BlueprintSkeleton.tsx
import { Skeleton } from "@/components/ui/skeleton";

export function BlueprintSkeleton() {
  return (
    <div className="flex h-screen flex-col bg-slate-950">
      {/* Header skeleton */}
      <div className="border-b border-slate-700/60 bg-slate-900/80 px-6 py-3 space-y-2 shrink-0">
        <div className="flex items-center justify-between">
          <Skeleton className="h-4 w-64" />
          <Skeleton className="h-6 w-32 rounded-md" />
        </div>
        <Skeleton className="h-3 w-72" />
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar skeleton */}
        <div className="w-52 shrink-0 border-r border-slate-700/60 p-3 space-y-1.5">
          <Skeleton className="h-3 w-28 mb-3" />
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-11 w-full rounded-md" />
          ))}
        </div>

        {/* Content skeleton */}
        <div className="flex-1 p-8 space-y-4">
          <Skeleton className="h-7 w-48" />
          <Skeleton className="h-4 w-full max-w-md" />
          <Skeleton className="h-4 w-5/6 max-w-sm" />
          <div className="mt-6 space-y-3">
            <Skeleton className="h-24 w-full rounded-lg" />
            <Skeleton className="h-24 w-full rounded-lg" />
            <Skeleton className="h-24 w-full rounded-lg" />
          </div>
        </div>
      </div>
    </div>
  );
}
