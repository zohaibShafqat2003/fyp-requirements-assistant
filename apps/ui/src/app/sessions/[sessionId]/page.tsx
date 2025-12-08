import { DdaPreviewPanel } from "./DdaPreviewPanel";

interface PageProps {
  params: { sessionId: string };
}

export default async function SessionPage({ params }: PageProps) {
  const { sessionId } = await (params as unknown as Promise<{ sessionId: string }>);

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-bold text-gray-900">🧠 L1 DDA Preview</h1>
        <p className="text-sm text-gray-600">
          Session:{" "}
          <code className="rounded bg-gray-100 px-2 py-0.5 text-xs">
            {sessionId}
          </code>
        </p>
        <p className="text-sm text-gray-500">
          Provide a project brief and see how AIMARES detects the domain and
          builds dynamic domain agents (DDAs).
        </p>
      </div>
      

      <DdaPreviewPanel sessionId={sessionId} />
    </main>
  );
}
