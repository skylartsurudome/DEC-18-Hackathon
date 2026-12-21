"use client";

// About 30 seconds: what you're into, the most you'd spend (private), the days you can't do, and your car.
import { useState } from "react";
import { ApiError, saveAnswers, type DateSpan, type Interest, type Me } from "@/lib/plan-client";
import { ErrorLine, Field, input, link, primary, secondary } from "./ui";

type Props = {
  planId: string; me: Me; interests: Interest[]; dateStart: string; dateEnd: string;
  onSaved: () => void; onCancel?: () => void;
};
const SEATS = [2, 3, 4, 5, 6, 7, 8, 9];

export default function AnswerForm({ planId, me, interests, dateStart, dateEnd, onSaved, onCancel }: Props) {
  const suggested = Object.entries(me.suggested_interests).filter(([, w]) => w >= 0.3).map(([k]) => k);
  const fromChat = !me.answered && suggested.length > 0;
  const [picked, setPicked] = useState<Set<string>>(
    () => new Set(me.answered ? Object.keys(me.interests).filter((k) => me.interests[k] > 0) : suggested));
  const [budget, setBudget] = useState(me.budget_max != null ? String(me.budget_max) : "");
  const [ranges, setRanges] = useState<DateSpan[]>(me.unavailable);
  const [note, setNote] = useState(me.unavailable_text ?? "");
  const [drives, setDrives] = useState(me.car_seats != null);
  const [seats, setSeats] = useState(me.car_seats ?? 5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = (k: string) => setPicked((s) => {
    const next = new Set(s);
    if (next.has(k)) next.delete(k); else next.add(k);
    return next;
  });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const amount = Number(budget);
    if (!budget || !Number.isFinite(amount) || amount < 10) {
      setError("Add the most you'd spend on this trip (at least $10).");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await saveAnswers(planId, {
        interests: Object.fromEntries([...picked].map((k) => [k, 1])), budget_max: amount,
        unavailable: ranges.filter((r) => r.start && r.end), unavailable_text: note.trim() || null,
        car_seats: drives ? seats : null,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-9">
      <fieldset className="space-y-3">
        <legend className="font-display text-2xl font-[800] [font-stretch:112%]">What are you into?</legend>
        <p className="text-sm text-fog">
          {fromChat ? "We picked a few from the group chat. Change anything." : "Pick as many as you like."}
        </p>
        <div className="flex flex-wrap gap-2">
          {interests.map((it) => {
            const on = picked.has(it.key);
            return (
              <button key={it.key} type="button" aria-pressed={on} onClick={() => toggle(it.key)}
                className={`rounded-full px-3.5 py-2 text-sm font-semibold ring-1 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-paper ${on ? "bg-signal text-night ring-signal" : "bg-panel text-paper ring-edge hover:ring-fog"}`}>
                {it.label}
              </button>
            );
          })}
        </div>
      </fieldset>

      <Field id="budget" label="The most you'd spend on this trip"
        hint={<><strong className="text-paper">Only you can see this.</strong> Friends only see whether a plan fits everyone.</>}>
        <div className="relative max-w-[12rem]">
          <span aria-hidden className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-fog">$</span>
          <input id="budget" inputMode="decimal" type="number" min={10} max={20000} step="any" value={budget}
            onChange={(e) => setBudget(e.target.value)} required className={`${input} pl-7`} aria-describedby="budget-hint" />
        </div>
      </Field>

      <fieldset className="space-y-3">
        <legend className="font-semibold">Days you can&apos;t do</legend>
        <p className="text-sm text-fog">Leave this empty if you&apos;re free the whole time. Only you see these dates.</p>
        {ranges.map((r, i) => (
          <div key={i} className="flex flex-wrap items-end gap-3">
            <div>
              <label htmlFor={`busy-from-${i}`} className="text-sm text-fog">From</label>
              <input id={`busy-from-${i}`} type="date" min={dateStart} max={dateEnd} value={r.start}
                onChange={(e) => setRanges((rs) => rs.map((x, j) => (j === i ? { ...x, start: e.target.value, end: x.end || e.target.value } : x)))}
                className={input} />
            </div>
            <div>
              <label htmlFor={`busy-to-${i}`} className="text-sm text-fog">To</label>
              <input id={`busy-to-${i}`} type="date" min={r.start || dateStart} max={dateEnd} value={r.end}
                onChange={(e) => setRanges((rs) => rs.map((x, j) => (j === i ? { ...x, end: e.target.value } : x)))} className={input} />
            </div>
            <button type="button" onClick={() => setRanges((rs) => rs.filter((_, j) => j !== i))} className={`${link} pb-3 text-sm`}>
              Remove
            </button>
          </div>
        ))}
        {ranges.length < 20 && (
          <button type="button" onClick={() => setRanges((rs) => [...rs, { start: "", end: "" }])} className={secondary}>
            Add dates
          </button>
        )}
        <div className="pt-2">
          <label htmlFor="busy-note" className="text-sm text-fog">Anything else about your schedule? (optional)</label>
          <input id="busy-note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500}
            placeholder="e.g. busy until the 12th, no Sundays" className={input} />
        </div>
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="font-semibold">Getting there</legend>
        <label className="flex items-center gap-3">
          <input type="checkbox" checked={drives} onChange={(e) => setDrives(e.target.checked)} className="size-5 accent-[#FF5A36]" />
          I can drive my car
        </label>
        {drives && (
          <div className="flex items-center gap-3">
            <label htmlFor="seats" className="text-sm text-fog">Seats, including yours</label>
            <select id="seats" value={seats} onChange={(e) => setSeats(Number(e.target.value))} className={`${input} w-24!`}>
              {SEATS.map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </div>
        )}
      </fieldset>

      <ErrorLine>{error}</ErrorLine>
      <div className="flex flex-wrap items-center gap-4">
        <button type="submit" disabled={busy} className={primary}>{busy ? "Saving…" : "Save my answers"}</button>
        {onCancel && <button type="button" onClick={onCancel} className={link}>Cancel</button>}
      </div>
    </form>
  );
}
