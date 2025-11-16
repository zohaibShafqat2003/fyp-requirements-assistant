"use client";
import { useState } from "react";

export default function BriefPage() {
  const [title, setTitle] = useState("");
  const [scope, setScope] = useState("");
  const [busy, setBusy] = useState(false);

  async function start() {
    setBusy(true);
    const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const res = await fetch(`${base}/sessions`, { method: "POST" });
    const json = await res.json();
    window.location.href = `/run/${json.session_id}`;
  }

  return (
    <div style={{ padding: 24 }}>
      <h1>Brief</h1>
      <label>Title<br/><input value={title} onChange={e=>setTitle(e.target.value)} /></label>
      <br/><br/>
      <label>Scope<br/><textarea value={scope} onChange={e=>setScope(e.target.value)} /></label>
      <br/><br/>
      <button onClick={start} disabled={!title || !scope || busy}>
        {busy ? "Starting..." : "Run"}
      </button>
    </div>
  );
}
