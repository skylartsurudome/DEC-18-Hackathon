"use client";

import { Lock, RefreshCw, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import NegotiationLog from "./NegotiationLog";
import RevealCard from "./RevealCard";
import snapshot from "./snapshot.json";
import type { Insights, SchedulingResult } from "./types";
import WeekView from "./WeekView";
import WindowCards from "./WindowCards";

type Source = "live" | "snapshot" | "loading";

async function callOrdinal<T>(contract: string, payload: unknown): Promise<T> {
  const res = await fetch("/api/agents/ordinal", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ contract, payload }),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) throw new Error(data.error ?? `HTTP ${res.status}`);
  return data.payload as T;
}

export default function OrdinalDemo() {
  const [result, setResult] = useState<SchedulingResult>(snapshot.result as SchedulingResult);
  const [insights, setInsights] = useState<Insights>(snapshot.insights.insights as unknown as Insights);
  const [source, setSource] = useState<Source>("loading");
  const [busy, setBusy] = useState(false);
  const [runKey, setRunKey] = useState(0);
  const [overrides, setOverrides] = useState<Record<string, number>>({});

  const run = useCallback(async () => {
    setBusy(true);
    try {
      const [r, ins] = await Promise.all([
        callOrdinal<SchedulingResult>("SchedulingRequest", snapshot.request),
        callOrdinal<{ insights: Insights }>("OrdinalInsightsRequest", {}),
      ]);
      setResult(r);
      setInsights(ins.insights);
      setOverrides({});
      setSource("live");
    } catch {
      setSource("snapshot");
    } finally {
      setRunKey((k) => k + 1);
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    // Fetch on mount; the offline snapshot is shown until (and unless) the agent answers.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void run();
  }, [run]);

  const editEstimate = async (workloadId: string, hours: number) => {
    const next = { ...overrides, [workloadId]: hours };
    setOverrides(next);
    if (source !== "live") return;
    setBusy(true);
    try {
      const ins = await callOrdinal<{ insights: Insights }>("OrdinalInsightsRequest", { overrides: next, focus_user: insights.reveal?.user_id, focus_day: insights.reveal?.date });
      setInsights(ins.insights);
    } finally {
      setBusy(false);
    }
  };

  const reveal = insights.reveal;
  const revealPerson = insights.people.find((p) => p.user_id === reveal?.user_id);
  const liveNeg = result.provenance.notes.some((n) => n.includes("real uAgent messages"));
  const counters = result.negotiation_log.filter((s) => s.action === "counter").length;
  const rounds = Math.max(0, ...result.negotiation_log.filter((s) => s.action !== "accept").map((s) => s.round));

  return (
    <main className="min-h-dvh bg-neutral-950 text-white">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:py-12 space-y-10">
        <header className="space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="uppercase tracking-[0.3em] text-[#FF5A36] font-bold">Jump · Ordinal</span>
            <span className="rounded-full bg-amber-400/15 px-2.5 py-0.5 font-semibold text-amber-300">Sample data · fictional friends</span>
            <span className={`rounded-full px-2.5 py-0.5 font-semibold ${source === "live" ? "bg-emerald-400/15 text-emerald-300" : "bg-neutral-800 text-neutral-400"}`}>
              {source === "live" ? (liveNeg ? "Live agent · real uAgent negotiation" : "Live agent") : source === "loading" ? "Connecting to agent…" : "Agent offline · recorded run"}
            </span>
          </div>
          <h1 className="text-4xl sm:text-6xl font-black leading-[0.95] tracking-tight">
            An empty calendar<br /><span className="text-[#FF5A36]">is not free time.</span>
          </h1>
          <p className="max-w-2xl text-neutral-400 text-lg">
            Ordinal finds when your group is <em>genuinely</em> free: it models the exam prep, assignments and protected
            time calendars miss, then each friend&apos;s private agent negotiates the window.
          </p>
        </header>

        <section className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <div className="space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-widest text-neutral-400">1 · The reveal</h2>
            {reveal && revealPerson ? (
              <RevealCard reveal={reveal} workloads={revealPerson.workloads} busy={busy || source !== "live"} onEdit={editEstimate} />
            ) : <p className="text-neutral-500">No hidden workload found.</p>}
          </div>
          <div className="space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-widest text-neutral-400">2 · The week Ordinal sees (Fri Jan 15 – Mon Jan 18)</h2>
            <WeekView people={insights.people} first={insights.first} last={insights.last} best={result.windows[0]} />
            <div className="flex items-start gap-2 rounded-xl bg-neutral-900 p-3 text-sm text-neutral-300">
              <Lock className="size-4 mt-0.5 shrink-0 text-[#FF5A36]" />
              <span><b>Friends see &ldquo;busy&rdquo;, never what or why.</b> Titles, courses and appointments stay inside each
                person&apos;s own agent; only availability and a public reason cross the boundary.</span>
            </div>
          </div>
        </section>

        <section className="grid gap-8 lg:grid-cols-2">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold uppercase tracking-widest text-neutral-400">
                3 · Personal agents negotiate <span className="normal-case tracking-normal text-neutral-500">({rounds} rounds, {counters} counters)</span>
              </h2>
              <button type="button" onClick={() => void run()} disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs font-bold text-black disabled:opacity-50">
                <RefreshCw className={`size-3.5 ${busy ? "animate-spin" : ""}`} /> Run again
              </button>
            </div>
            <NegotiationLog steps={result.negotiation_log} agents={insights.agents ?? {}} live={liveNeg} runKey={runKey} />
          </div>
          <div className="space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-widest text-neutral-400">4 · Top 3 windows</h2>
            <WindowCards windows={result.windows} modifications={result.suggested_modifications} />
            <div className="flex items-start gap-2 text-xs text-neutral-500">
              <ShieldCheck className="size-4 shrink-0" />
              <span>Invisible workload protected: {Object.entries(result.hidden_workload_hours).map(([u, h]) => `${u.replace("usr_", "")} ${h} h`).join(", ")}.
                {" "}{result.provenance.notes.join(" ")}</span>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
