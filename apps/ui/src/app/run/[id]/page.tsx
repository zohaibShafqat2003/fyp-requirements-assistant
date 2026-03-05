// apps/ui/src/app/run/[id]/page.tsx
import { Suspense } from "react";
import { RunClient } from "./RunClient";
import { BlueprintClient } from "./BlueprintClient";
import { BlueprintSkeleton } from "@/components/blueprint/BlueprintSkeleton";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ view?: string }>;
};

export default async function RunPage({ params, searchParams }: Props) {
  const { id } = await params;
  const { view } = await searchParams;
  const apiBase =
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

  // ?view=trace → legacy trace view (RunClient)
  // default     → new Blueprint dashboard (BlueprintClient)
  if (view === "trace") {
    return <RunClient sessionId={id} apiBase={apiBase} />;
  }

  return (
    <Suspense fallback={<BlueprintSkeleton />}>
      <BlueprintClient runId={id} apiBase={apiBase} />
    </Suspense>
  );
}
