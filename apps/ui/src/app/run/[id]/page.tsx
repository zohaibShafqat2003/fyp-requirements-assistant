// apps/ui/src/app/run/[id]/page.tsx
import { RunClient } from "./RunClient";

type Props = { params: Promise<{ id: string }> };

export default async function RunPage({ params }: Props) {
  const { id } = await params;
  const apiBase =
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return <RunClient sessionId={id} apiBase={apiBase} />;
}
