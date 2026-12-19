"use client";

import { useCallback, useEffect, useState } from "react";
import EventCard from "./EventCard";
import OptionPanel from "./OptionPanel";
import SimulationReplay from "./SimulationReplay";
import WeightTuner from "./WeightTuner";
import { LABELS, firstName, money, resplit } from "./format";
import type { CompactRun, EventProposal, RSVPStatus, Ranked } from "./types";

type Source = "connecting" | "live" | "recorded";

async function post<T>(body: unknown): Promise<T> {
  const res = await fetch("/atlas/api", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data?.error ?? `HTTP ${res.status}`);
  return data as T;
}

// Offline only: same proposal shape the agent builds (agents/atlas/src/jump_atlas/commit.py::propose).
function localProposal(run: CompactRun, rec: Ranked): EventProposal {
  const c = rec.candidate;
  const id = `evt_local_${c.candidate_id}`;
  return {
    event_id: id, experience_id: run.plan.experience_id, group_id: "grp_the_group_chat",
    title: `${c.destination.region ?? c.destination.name}: ${c.accommodation?.name ?? c.destination.name}`,
    location: c.accommodation?.location ?? { name: c.destination.name }, start: c.start, end: c.end, selected: rec,
    alternatives: run.plan.recommendations.filter((r) => r.label !== rec.label), price_per_person_estimate: c.expenses.per_person,
    rsvps: c.participants.map((u) => ({ event_id: id, user_id: u, status: "pending" })), committed_count: 0,
    min_participants: Math.max(2, Math.ceil(c.participants.length / 2)), status: "proposed",
  };
}

export default function AtlasExperience({ recorded }: { recorded: CompactRun }) {
  const [run, setRun] = useState<CompactRun>(recorded);
  const [source, setSource] = useState<Source>("connecting");
  const [selected, setSelected] = useState<Ranked["label"]>("best_overall");
  const [proposal, setProposal] = useState<EventProposal | null>(recorded.proposal ?? null);
  const [busy, setBusy] = useState(false);
  const [running, setRunning] = useState(false);
  const [rerunNote, setRerunNote] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    post<CompactRun>({ action: "plan" })
      .then((live) => { if (!cancelled) { setRun(live); setSource("live"); setProposal(null); } })
      .catch(() => { if (!cancelled) setSource("recorded"); });
    return () => { cancelled = true; };
  }, []);

  const propose = useCallback(async (label: Ranked["label"]) => {
    const rec = run.plan.recommendations.find((r) => r.label === label);
    if (!rec) return;
    setBusy(true);
    try {
      setProposal(source === "live" ? await post<EventProposal>({ action: "propose", plan: run.plan, label }) : localProposal(run, rec));
    } finally {
      setBusy(false);
      document.getElementById("event")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [run, source]);

  const onRsvp = useCallback(async (userId: string, status: RSVPStatus) => {
    if (!proposal) return;
    const before = proposal.price_per_person_estimate;
    const beforeN = proposal.committed_count;
    setBusy(true);
    try {
      let next: EventProposal;
      if (source === "live") {
        next = await post<EventProposal>({ action: "rsvp", event_id: proposal.event_id, user_id: userId, status, proposal });
      } else {
        const rsvps = proposal.rsvps.map((r) => (r.user_id === userId ? { ...r, status } : r));
        const going = proposal.selected.candidate.participants.filter((u) => rsvps.find((r) => r.user_id === u)?.status === "in");
        const base = proposal.selected.candidate.expenses;
        next = { ...proposal, rsvps, committed_count: going.length, price_per_person_estimate: going.length ? resplit(base, going).per_person : base.per_person };
      }
      setProposal(next);
      const verb = { in: "is in", maybe: "is a maybe", out: "can't make it", pending: "hasn't answered" }[status];
      const d = next.price_per_person_estimate - before;
      if (beforeN && next.committed_count !== beforeN && Math.abs(d) >= 0.01)
        return `${firstName(userId)} ${verb}: the average share ${d < 0 ? "drops" : "rises"} ${money(Math.abs(d), true)} to ${money(next.price_per_person_estimate, true)}.`;
      return `${firstName(userId)} ${verb}. ${next.committed_count} of ${next.selected.candidate.participants.length} committed.`;
    } catch (e) {
      return `Couldn't save that answer: ${String(e)}`;
    } finally {
      setBusy(false);
    }
  }, [proposal, source]);

  const addToCalendar = useCallback(async () => {
    if (!proposal) return;
    if (proposal.committed_count < proposal.min_participants) return `Calendar invites go out once ${proposal.min_participants} people are in.`;
    if (source !== "live") return "Start the Atlas agent to generate the calendar invite.";
    try {
      const ev = await post<{ calendar_ics: string }>({ action: "confirm", event_id: proposal.event_id, proposal });
      const url = URL.createObjectURL(new Blob([ev.calendar_ics], { type: "text/calendar" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: "jump-trip.ics" });
      a.click();
      URL.revokeObjectURL(url);
      return "Calendar invite downloaded.";
    } catch (e) {
      return String(e);
    }
  }, [proposal, source]);

  const rerun = useCallback(async (weights: Record<string, number>) => {
    setRunning(true);
    setRerunNote(null);
    try {
      const prev = run.plan.recommendations;
      const next = await post<CompactRun>({ action: "plan", weights });
      setRun(next);
      const changed = next.plan.recommendations.filter((r) => prev.find((p) => p.label === r.label)?.candidate.candidate_id !== r.candidate.candidate_id);
      setRerunNote(changed.length
        ? `New picks for ${changed.map((r) => `${LABELS[r.label].toLowerCase()} (${r.candidate.accommodation?.name})`).join(", ")}.`
        : "Same three picks: they hold up under these weights.");
    } catch (e) {
      setRerunNote(`The simulation couldn't run: ${String(e)}`);
    } finally {
      setRunning(false);
    }
  }, [run]);

  const recs = run.plan.recommendations;
  return (
    <div className="space-y-20">
      <div className="space-y-3">
        <p className="text-sm text-[#8B97A5]">
          Atlas by Jump plans the Tahoe trip for six friends.{" "}
          <span className="rounded-full bg-[#161C24] px-2 py-0.5 text-xs text-[#EEF2F5]">Sample data: fictional people, illustrative prices</span>{" "}
          <span className="rounded-full bg-[#161C24] px-2 py-0.5 text-xs text-[#EEF2F5]">
            {source === "live" ? `Live run from the agent (${run.plan.provenance.mode} data)` : source === "recorded" ? "Recorded run: agent offline" : "Connecting to the agent…"}
          </span>
        </p>
        <SimulationReplay key={run.plan.simulation.duration_ms + (run.recorded ? "r" : "l")} run={run} selected={selected} onSelect={setSelected} />
      </div>

      {recs.length ? (
        <OptionPanel recs={recs} selected={selected} onSelect={setSelected} onPropose={propose} proposing={busy} />
      ) : (
        <p className="text-lg">No configuration passed every hard limit. {run.plan.revision_request?.reason}</p>
      )}

      <div className="grid gap-12 lg:grid-cols-[minmax(0,28rem)_1fr]">
        <div id="event" className="scroll-mt-8">
          {proposal ? (
            <EventCard proposal={proposal} onRsvp={onRsvp} onAddToCalendar={addToCalendar} sample busy={busy}
              onSuggestChanges={() => document.getElementById("tune")?.scrollIntoView({ behavior: "smooth" })} />
          ) : (
            <p className="text-[#8B97A5]">Pick an option above and send it to the group chat to get the event card.</p>
          )}
        </div>
        <div className="space-y-3">
          <WeightTuner weights={run.plan.simulation.weights} onRun={rerun} running={running}
            disabled={source === "live" ? null : "Re-running needs the Atlas agent (bash scripts/run-agent.sh atlas)."} />
          {rerunNote && <p role="status" className="text-sm">{rerunNote}</p>}
        </div>
      </div>

      <footer className="space-y-2 border-t border-[#222A35] pt-6 text-xs text-[#8B97A5] max-w-[80ch]">
        <p>Sources: {run.plan.provenance.sources.map((s) => `${s.name}${s.is_mock ? " (sample)" : ""}`).join("; ")}.</p>
        {run.plan.provenance.notes.map((n) => <p key={n}>{n}</p>)}
      </footer>
    </div>
  );
}
