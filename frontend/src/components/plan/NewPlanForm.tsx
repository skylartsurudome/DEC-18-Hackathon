"use client";

// Start a plan: the organizer's name, the idea, a date range, trip length, and (optionally) the group chat.
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, createPlan } from "@/lib/plan-client";
import { ErrorLine, Field, input, primary } from "./ui";

// The visitor's own calendar date (toISOString would give the UTC date: tomorrow, on a US evening).
const localDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const NIGHTS = Array.from({ length: 14 }, (_, i) => i + 1);

export default function NewPlanForm() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tz, setTz] = useState("America/Los_Angeles");
  const [today, setToday] = useState("");
  const [nightsMin, setNightsMin] = useState(1);
  const [nightsMax, setNightsMax] = useState(2);

  useEffect(() => {
    // Browser-only values, read after mount so the server render stays deterministic.
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    setTz(zone || "America/Los_Angeles"); // eslint-disable-line react-hooks/set-state-in-effect
    setToday(localDate(new Date()));
  }, []);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const text = (k: string) => String(f.get(k) ?? "").trim();
    setBusy(true);
    setError(null);
    try {
      const id = await createPlan({
        organizer_name: text("name"), idea: text("idea"), date_start: text("from"), date_end: text("to"),
        nights_min: nightsMin, nights_max: Math.max(nightsMin, nightsMax), tz,
        origin: text("origin") || undefined, chat_text: text("chat") || undefined,
      });
      router.push(`/p/${id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't reach Jump. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-7">
      <Field id="name" label="Your name">
        <input id="name" name="name" required maxLength={60} autoComplete="given-name" className={input} />
      </Field>
      <Field id="idea" label="What's the plan?" hint="Your friends see this when they open the link.">
        <input id="idea" name="idea" required maxLength={500} placeholder="Big Sur weekend in March" className={input} aria-describedby="idea-hint" />
      </Field>
      <fieldset className="space-y-1.5">
        <legend className="font-semibold">Which dates could work?</legend>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="from" className="text-sm text-fog">From</label>
            <input id="from" name="from" type="date" required min={today || undefined} className={input} />
          </div>
          <div>
            <label htmlFor="to" className="text-sm text-fog">To</label>
            <input id="to" name="to" type="date" required min={today || undefined} className={input} />
          </div>
        </div>
        <p className="text-sm text-fog">A range is fine. Jump finds the days that work for everyone inside it.</p>
      </fieldset>
      <fieldset className="space-y-1.5">
        <legend className="font-semibold">How many nights?</legend>
        <div className="flex items-center gap-3">
          <label htmlFor="nights-min" className="sr-only">At least</label>
          <select id="nights-min" value={nightsMin} onChange={(e) => setNightsMin(Number(e.target.value))} className={`${input} w-24!`}>
            {NIGHTS.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <span className="text-fog">to</span>
          <label htmlFor="nights-max" className="sr-only">At most</label>
          <select id="nights-max" value={Math.max(nightsMin, nightsMax)} onChange={(e) => setNightsMax(Number(e.target.value))} className={`${input} w-24!`}>
            {NIGHTS.filter((n) => n >= nightsMin).map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
        <p className="text-sm text-fog">Trips stay on weekends and holidays unless the dates call for more.</p>
      </fieldset>
      <Field id="origin" label="Leaving from (optional)">
        <input id="origin" name="origin" maxLength={120} placeholder="Oakland" className={input} />
      </Field>
      <details className="rounded-2xl bg-panel/60 px-4 py-3 ring-1 ring-rule">
        <summary className="cursor-pointer font-semibold focus-visible:outline-2 focus-visible:outline-paper">Paste your group chat (optional)</summary>
        <div className="mt-3 space-y-1.5">
          <label htmlFor="chat" className="text-sm text-fog">
            We use your chat only to suggest everyone&apos;s interests. We don&apos;t keep the chat.
          </label>
          <textarea id="chat" name="chat" rows={6} maxLength={100_000} placeholder={"Maya: ok we're actually doing big sur\nTheo: down if it's cheap"} className={input} />
        </div>
      </details>
      <p className="text-sm text-fog">Times are shown in {tz.replace(/_/g, " ")}.</p>
      <ErrorLine>{error}</ErrorLine>
      <button type="submit" disabled={busy} className={primary}>{busy ? "Creating the plan…" : "Create the plan"}</button>
    </form>
  );
}
