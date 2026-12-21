"use client";

// Someone opened the plan link: one field and they're in. No account; this device keeps their private token.
import { useState } from "react";
import { ApiError, joinPlan, type PlanView } from "@/lib/plan-client";
import { ErrorLine, Field, input, primary } from "./ui";

export default function JoinCard({ view, onJoined }: { view: PlanView; onJoined: () => void }) {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await joinPlan(view.id, name.trim());
      onJoined();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't reach Jump. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="max-w-md space-y-5">
      <Field id="join-name" label="Your name" hint="No account needed. This device remembers you.">
        <input id="join-name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={60}
          autoComplete="given-name" className={input} aria-describedby="join-name-hint" />
      </Field>
      <ErrorLine>{error}</ErrorLine>
      <button type="submit" disabled={busy || !name.trim()} className={primary}>{busy ? "Joining…" : "Join the plan"}</button>
    </form>
  );
}
