"use client";

// Reusable event card (integration drops this into the consumer flow on "/").
// Honest bandwagon: committed_count counts real "in" RSVPs; every price is recomputed from the expense items.
import { useMemo, useState } from "react";
import { day as dayIn, money, resplit, time as timeIn, who } from "./format";
import type { EventProposal, RSVPStatus } from "./types";

export type EventCardProps = {
  proposal: EventProposal;
  /** Answer for a person. Resolve with a message describing the computed change. */
  onRsvp: (userId: string, status: RSVPStatus) => Promise<string | void>;
  onAddToCalendar?: () => Promise<string | void>;
  onSuggestChanges?: () => void;
  /** Sample data: let the viewer answer for each fictional friend. */
  sample?: boolean;
  busy?: boolean;
  /** Real groups: the viewer's participant id (they answer only for themselves), display names, the plan's time
   * zone, and why the viewer can't answer (e.g. they joined after the options were found). */
  me?: string;
  names?: Record<string, string>;
  tz?: string;
  lockedReason?: string | null;
};

const STATUS_TEXT: Record<RSVPStatus, string> = { in: "in", maybe: "maybe", out: "can't make it", pending: "hasn't answered" };

export default function EventCard({ proposal, onRsvp, onAddToCalendar, onSuggestChanges, sample, busy, me, names, tz,
  lockedReason }: EventCardProps) {
  const day = (iso: string) => dayIn(iso, tz);
  const time = (iso: string) => timeIn(iso, tz);
  const firstName = (id: string) => who(id, names);
  const people = proposal.selected.candidate.participants;
  const [actingAs, setActingAs] = useState(me ?? people[0]);
  const [message, setMessage] = useState<string | null>(null);
  const [showSplit, setShowSplit] = useState(false);
  const status = useMemo(() => Object.fromEntries(proposal.rsvps.map((r) => [r.user_id, r.status])) as Record<string, RSVPStatus>, [proposal]);
  const going = people.filter((u) => status[u] === "in");
  const base = proposal.selected.candidate.expenses;
  const split = going.length ? resplit(base, going) : null;
  const c = proposal.selected.candidate;

  async function answer(s: RSVPStatus) {
    const msg = await onRsvp(actingAs, s);
    setMessage(msg || `${firstName(actingAs)} is ${STATUS_TEXT[s]}.`);
    const next = people.find((u) => u !== actingAs && (status[u] ?? "pending") === "pending");
    if (sample && next) setActingAs(next);
  }

  return (
    <article aria-labelledby="evt-title" className="overflow-hidden rounded-[28px] bg-[#161C24] ring-1 ring-[#222A35] max-w-md w-full">
      <Cover title={proposal.title} />
      <div className="space-y-5 p-6">
        <header>
          <h2 id="evt-title" className="font-display text-3xl font-[800] leading-none [font-stretch:115%]">{proposal.title}</h2>
          <p className="mt-2 text-[#8B97A5]">{day(proposal.start)} to {day(c.transport.return_at)}.{proposal.location.name && proposal.location.name !== proposal.title && ` ${proposal.location.name}.`}</p>
        </header>

        <div className="flex items-end justify-between gap-4">
          <div>
            <p aria-live="polite" className="font-display text-5xl font-[800] tabular-nums [font-stretch:110%]">
              {money(proposal.price_per_person_estimate)}
            </p>
            <p className="text-sm text-[#8B97A5]">
              {going.length > 1 ? `average per person, split among the ${going.length} who are in`
                : going.length === 1 ? "with just 1 person in so far: it drops as more join" : "average per person if everyone comes"}
            </p>
          </div>
          <p className="text-right text-sm"><span className="block font-display text-3xl font-[800] tabular-nums">{proposal.committed_count}/{people.length}</span>
            <span className="text-[#8B97A5]">in, {proposal.min_participants} needed</span></p>
        </div>

        <ul className="flex flex-wrap gap-2" aria-label="Friends">
          {people.map((u) => {
            const s = status[u] ?? "pending";
            const ring = s === "in" ? "ring-[#FF5A36]" : s === "maybe" ? "ring-[#C9A227]" : s === "out" ? "ring-[#3A4350] opacity-50" : "ring-[#2A3340]";
            return (
              <li key={u}>
                <button type="button" disabled={!sample} onClick={() => setActingAs(u)} aria-pressed={sample ? actingAs === u : undefined}
                  aria-label={`${firstName(u)}${u === me ? " (you)" : ""}: ${STATUS_TEXT[s]}${sample ? ". Answer as " + firstName(u) : ""}`}
                  title={`${firstName(u)}: ${STATUS_TEXT[s]}`}
                  className={`grid size-11 place-items-center rounded-full bg-[#0D1117] text-sm font-bold ring-2 ${ring} ${(sample && actingAs === u) || (!sample && u === me) ? "outline-2 outline-offset-2 outline-white" : ""} focus-visible:outline-2 focus-visible:outline-white`}>
                  {firstName(u).slice(0, 2)}
                </button>
              </li>
            );
          })}
        </ul>
        <p className="text-sm text-[#8B97A5]">{c.transport.vehicles.join(" + ")}. Leaves {day(c.transport.depart_at)} at {time(c.transport.depart_at)}.</p>

        <div className="space-y-2">
          {sample && <p className="text-sm">Answering as <strong>{firstName(actingAs)}</strong> <span className="text-[#8B97A5]">(sample friend; tap a face to switch)</span></p>}
          {lockedReason && <p className="text-sm text-[#EEF2F5]">{lockedReason}</p>}
          <div className={`grid gap-2 ${onSuggestChanges ? "grid-cols-3" : "grid-cols-2"}`}>
            <button type="button" disabled={busy || !!lockedReason} onClick={() => answer("in")} className={`${onSuggestChanges ? "col-span-3" : "col-span-2"} rounded-full bg-[#FF5A36] py-3 text-lg font-bold text-[#0D1117] hover:bg-[#ff7350] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white`}>I&apos;m in</button>
            <button type="button" disabled={busy || !!lockedReason} onClick={() => answer("maybe")} className="rounded-full bg-[#222A35] py-2 text-sm font-semibold hover:bg-[#2A3340] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-white">Maybe</button>
            <button type="button" disabled={busy || !!lockedReason} onClick={() => answer("out")} className="rounded-full bg-[#222A35] py-2 text-sm font-semibold hover:bg-[#2A3340] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-white">Can&apos;t make it</button>
            {onSuggestChanges && <button type="button" onClick={onSuggestChanges} className="rounded-full bg-[#222A35] py-2 text-sm font-semibold hover:bg-[#2A3340] focus-visible:outline-2 focus-visible:outline-white">Suggest changes</button>}
          </div>
          {message && <p role="status" className="text-sm text-[#EEF2F5]">{message}</p>}
        </div>

        <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm font-semibold text-[#6CC4E8]">
          <button type="button" onClick={() => setShowSplit((v) => !v)} aria-expanded={showSplit} className="hover:underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-white">View breakdown</button>
          {onAddToCalendar && <button type="button" onClick={async () => setMessage((await onAddToCalendar()) || null)} className="hover:underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-white">Add to calendar</button>}
          <button type="button" onClick={async () => {
            try { await navigator.clipboard.writeText(window.location.href); setMessage("Invite link copied."); }
            catch { setMessage("Copy this page's address to invite someone."); }
          }} className="hover:underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-white">Invite</button>
        </div>
        {showSplit && (
          <table className="w-full text-sm tabular-nums">
            <tbody>
              {(split ? Object.entries(split.per_member) : Object.entries(base.per_member)).map(([u, v]) => (
                <tr key={u} className="border-t border-[#222A35]"><td className="py-1">{firstName(u)}</td><td className="text-right">{money(v, true)}</td></tr>
              ))}
            </tbody>
            <caption className="caption-bottom pt-2 text-left text-xs text-[#8B97A5]">
              {split ? "Lodging, car and gas are shared among people who are in; lift tickets, food and activities stay personal." : "If everyone comes."}
            </caption>
          </table>
        )}
        <p className="text-xs text-[#8B97A5]">Nothing is booked or paid until someone approves each reservation.</p>
      </div>
    </article>
  );
}

// Original artwork (no stock photo): ridgelines over a lake, in the Jump palette.
function Cover({ title }: { title: string }) {
  return (
    <svg viewBox="0 0 400 170" className="block h-40 w-full" role="img" aria-label={`Illustration for ${title}`}>
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1B2533" /><stop offset="1" stopColor="#FF5A36" stopOpacity="0.55" /></linearGradient>
        <linearGradient id="lake" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#24435A" /><stop offset="1" stopColor="#0D1117" /></linearGradient>
      </defs>
      <rect width="400" height="170" fill="url(#sky)" />
      <circle cx="300" cy="78" r="22" fill="#FFD9CC" opacity="0.85" />
      <path d="M0 120 L60 70 L95 98 L150 40 L205 100 L250 72 L300 108 L345 62 L400 104 V170 H0Z" fill="#0F1620" />
      <path d="M150 40 L168 60 L158 58 L150 66 L142 57 L134 60Z M345 62 L358 76 L350 75 L345 80 L339 74Z" fill="#EEF2F5" opacity="0.9" />
      <rect y="122" width="400" height="48" fill="url(#lake)" />
      <path d="M40 140 H120 M200 150 H330 M90 158 H170" stroke="#6CC4E8" strokeOpacity="0.35" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
