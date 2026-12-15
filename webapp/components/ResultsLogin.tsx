"use client";

import { useState } from "react";

export default function ResultsLogin() {
  const [code, setCode] = useState("");
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(false);
    const res = await fetch("/api/results-login", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ code }) }).catch(() => null);
    setBusy(false);
    if (!res?.ok) return setError(true);
    // back to the Scoreboard when it sent the reader here; only those addresses are followed
    const next = new URLSearchParams(window.location.search).get("next") ?? "";
    if (/^\/(nautic|watch)\/scoreboard$/.test(next)) window.location.assign(next);
    else window.location.reload();
  }
  return (
    <main className="login panel">
      <h1>Evaluation results</h1>
      <p className="muted small">This page is private. Enter its own access code, not the desk’s.</p>
      <form onSubmit={submit} className="row">
        <label className="label" htmlFor="code" style={{ width: "100%" }}>
          Access code
        </label>
        <input id="code" type="password" value={code} onChange={(e) => setCode(e.target.value)} autoFocus autoComplete="current-password" />
        <button className="btn" disabled={busy || !code}>
          Enter
        </button>
        {error && <span className="badge error">Wrong code</span>}
      </form>
    </main>
  );
}
