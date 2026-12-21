"use client";

// One recommendation at a time, chosen with a three-way switcher (the scatter's winner dots select it too).
import { useState } from "react";
import { LABELS, day as dayIn, dayKey as dayKeyIn, money, time as timeIn, who } from "./format";
import type { Ranked } from "./types";

type Props = {
  recs: Ranked[];
  selected: Ranked["label"];
  onSelect: (l: Ranked["label"]) => void;
  onPropose: (l: Ranked["label"]) => void;
  proposing: boolean;
  /** Real groups: display names by participant id, the plan's time zone, and whether this viewer may send an
   * option to the group (the organizer). */
  names?: Record<string, string>;
  tz?: string;
  canPropose?: boolean;
  whyTitle?: string;
  /** Plain-language reasons per label, replacing the engine's own wording. */
  whyText?: Partial<Record<Ranked["label"], string>>;
};

export default function OptionPanel({ recs, selected, onSelect, onPropose, proposing, names, tz, canPropose = true,
  whyTitle = "Why Atlas picked it", whyText }: Props) {
  const day = (iso: string) => dayIn(iso, tz);
  const time = (iso: string) => timeIn(iso, tz);
  const dayKey = (iso: string) => dayKeyIn(iso, tz);
  const firstName = (id: string) => who(id, names);
  const [showBreakdown, setShowBreakdown] = useState(false);
  const r = recs.find((x) => x.label === selected) ?? recs[0];
  if (!r) return null;
  const c = r.candidate;
  const e = c.expenses;
  const days = new Map<string, typeof c.activities>();
  for (const a of c.activities) {
    const k = dayKey(a.start);
    days.set(k, [...(days.get(k) ?? []), a]);
  }

  return (
    <section aria-labelledby="opt-title" className="space-y-6">
      <div role="tablist" aria-label="Recommendations" className="inline-flex rounded-full bg-[#161C24] p-1">
        {recs.map((x) => (
          <button key={x.label} role="tab" aria-selected={x.label === r.label} type="button"
            onClick={() => { onSelect(x.label); setShowBreakdown(false); }}
            className={`whitespace-nowrap rounded-full px-3 py-2 text-sm font-semibold sm:px-4 transition-colors focus-visible:outline-2 focus-visible:outline-white ${x.label === r.label ? "bg-[#FF5A36] text-[#0D1117]" : "text-[#8B97A5] hover:text-[#EEF2F5]"}`}>
            {LABELS[x.label]}
          </button>
        ))}
      </div>

      <div className="grid gap-8 lg:grid-cols-[1.1fr_1fr]">
        <div className="space-y-5">
          <div>
            <h2 id="opt-title" className="font-display text-[clamp(1.9rem,4.5vw,3rem)] font-[800] leading-[0.95] [font-stretch:115%]">
              {c.accommodation?.name ?? c.destination.name}
            </h2>
            <p className="mt-2 text-[#8B97A5]">
              {c.accommodation && c.accommodation.location.name !== c.accommodation.name && `${c.accommodation.location.name}. `}
              Leave {day(c.transport.depart_at)}, {time(c.transport.depart_at)}; head
              home {day(c.transport.return_at)}, {time(c.transport.return_at)}.
            </p>
          </div>
          <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1">
            <p className="font-display text-5xl font-[800] tabular-nums [font-stretch:110%]">{money(e.per_person)}</p>
            <p className="text-[#8B97A5]">average per person, everyone going. Highest share {money(r.score.cost_per_person)}.</p>
          </div>
          <ul className="flex flex-wrap gap-2" aria-label="Who pays what">
            {Object.entries(e.per_member).map(([u, v]) => (
              <li key={u} className="rounded-full bg-[#161C24] px-3 py-1 text-sm tabular-nums">
                {firstName(u)} <span className="text-[#8B97A5]">{money(v)}</span>
              </li>
            ))}
          </ul>
          <p className="text-sm text-[#EEF2F5]">{c.transport.vehicles.join(" + ")}, {Math.round(c.transport.travel_minutes_each_way / 6) / 10} h each way.
            {c.transport.notes.map((n) => <span key={n} className="block text-[#8B97A5]">{n}</span>)}</p>

          <div>
            <h3 className="mb-2 font-semibold">{whyTitle}</h3>
            <p className="mb-3 text-sm text-[#8B97A5] max-w-[70ch]">{whyText?.[r.label] ?? r.why_selected}</p>
            <ul className="space-y-2 text-sm max-w-[70ch]">
              {r.computed_comparisons.map((x) => <li key={x} className="border-l-2 border-[#FF5A36] pl-3">{x}</li>)}
            </ul>
          </div>

          <div><button type="button" onClick={() => setShowBreakdown((v) => !v)} aria-expanded={showBreakdown}
            className="text-sm font-semibold text-[#6CC4E8] underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-white">
            {showBreakdown ? "Hide breakdown" : "View breakdown"}
          </button></div>
          {showBreakdown && (
            <table className="w-full text-sm tabular-nums">
              <thead className="text-left text-[#8B97A5]"><tr><th className="py-1 font-normal">Item</th><th className="font-normal">Split</th><th className="text-right font-normal">Each</th><th className="text-right font-normal">Total</th></tr></thead>
              <tbody>
                {e.items.map((it) => (
                  <tr key={it.label} className="border-t border-[#222A35] align-top">
                    <td className="py-1.5 pr-2">{it.label}</td>
                    <td className="pr-2 text-[#8B97A5]">{it.split_among.length === c.participants.length ? "everyone" : it.split_among.map(firstName).join(", ")}</td>
                    <td className="text-right">{money(it.per_person, true)}</td>
                    <td className="text-right">{money(it.total, true)}</td>
                  </tr>
                ))}
                <tr className="border-t border-[#2A3340] font-semibold"><td className="py-1.5">Total</td><td /><td /><td className="text-right">{money(e.total, true)}</td></tr>
              </tbody>
            </table>
          )}

          {canPropose && <div><button type="button" disabled={proposing} onClick={() => onPropose(r.label)}
            className="rounded-full bg-[#FF5A36] px-6 py-3 font-semibold text-[#0D1117] hover:bg-[#ff7350] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
            {proposing ? "Sending to the group…" : "Send to the group chat"}
          </button></div>}
        </div>

        <div className="space-y-6">
          <div>
            <h3 className="mb-3 font-semibold">The plan</h3>
            <ol className="space-y-4">
              {[...days.entries()].map(([k, acts]) => (
                <li key={k}>
                  <p className="text-sm font-semibold text-[#8B97A5]">{day(acts[0].start)}</p>
                  <ul className="mt-1 space-y-1 text-sm">
                    {acts.map((a) => (
                      <li key={a.activity_id} className="grid grid-cols-[4.5rem_1fr] gap-2">
                        <span className="tabular-nums text-[#8B97A5]">{time(a.start)}</span>
                        <span>{a.name}{a.participants.length < c.participants.length && a.participants.length > 0 &&
                          <span className="text-[#8B97A5]"> ({a.participants.map(firstName).join(", ")})</span>}
                          {a.weather_sensitive && <span className="text-[#8B97A5]">, weather permitting</span>}</span>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ol>
          </div>
          <div>
            <h3 className="mb-2 font-semibold">Weather</h3>
            {r.weather.every((w) => w.high_f == null && /no forecast/i.test(w.summary)) ? (
              <p className="text-sm text-[#8B97A5]">No forecast for these dates yet.</p>
            ) : (
              <>
                <ul className="space-y-1 text-sm">
                  {r.weather.map((w) => (
                    <li key={w.day} className="flex justify-between gap-3"><span>{day(w.day + "T12:00:00Z")}</span>
                      <span className="text-right text-[#8B97A5]">{w.summary}{w.high_f != null && `, ${Math.round(w.high_f)}°/${Math.round(w.low_f ?? 0)}°F`}</span></li>
                  ))}
                </ul>
                <p className="mt-1 text-xs text-[#8B97A5]">{r.weather[0]?.source}</p>
              </>
            )}
          </div>
          <Details title="Risks and backups" items={[...r.risks, ...r.backup_plans]} />
          <Details title="To book (with your approval)" items={r.reservation_requirements} />
          {r.tradeoffs.length > 0 && <Details title="Trade-offs" items={r.tradeoffs} />}
        </div>
      </div>
    </section>
  );
}

function Details({ title, items }: { title: string; items: string[] }) {
  return (
    <details className="group rounded-xl bg-[#161C24] px-4 py-3">
      <summary className="cursor-pointer font-semibold focus-visible:outline-2 focus-visible:outline-white">{title} <span className="text-[#8B97A5] font-normal">({items.length})</span></summary>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#C9D1DA]">{items.map((x) => <li key={x}>{x}</li>)}</ul>
    </details>
  );
}
