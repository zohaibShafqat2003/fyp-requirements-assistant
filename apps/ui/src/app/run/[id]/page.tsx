// apps/ui/src/app/run/[id]/page.tsx
import RunClient from "./RunClient";

export default async function RunPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <RunClient sid={id} />;
}
