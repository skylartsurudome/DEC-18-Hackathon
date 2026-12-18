"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChatReplay, colorFor } from "./ChatReplay";
import { ConsensusCard } from "./ConsensusCard";
import { MemberCard } from "./MemberCard";
import sample from "./sample-analysis.json";
import type { Correction, Priorities, SynapseAnalysis } from "./types";

const SAMPLE = sample as unknown as SynapseAnalysis;
const DEFAULT_PRI: Priorities = { majority: 0.45, fairness: 0.3, enthusiasm: 0.1 };
const PASTE_HINT = `Ana: we should do a beach day saturday
Ben: I'm down if it's cheap, 40 is my max
Cal: lowkey I'd rather do karaoke than the beach lol
Ana: karaoke after the beach?? 🔥
Cal: I'm in. I work saturdays till 2 tho`;

type Source = "agent" | "snapshot";

export function SynapseScene() {
  const [a, setA] = useState<SynapseAnalysis>(SAMPLE);
  const [source, setSource] = useState<Source>("snapshot");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pri, setPri] = useState<Priorities>(DEFAULT_PRI);
  const [corrections, setCorrections] = useState<Correction[]>([]);
  const [chatText, setChatText] = useState<string | null>(null);
  const [pasteOpen, setPasteOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [replayKey, setReplayKey] = useState("sample");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const run = useCallback(
    async (next: { pri?: Priorities; corrections?: Correction[]; chatText?: string | null }, replay = false) => {
      setBusy(true);
      setError(null);
      const payload: Record<string, unknown> = {
        priorities: { ...(next.pri ?? pri), dissent: 0.1, history: 0.05 },
        corrections: next.corrections ?? corrections,
      };
      const text = next.chatText !== undefined ? next.chatText : chatText;
      if (text) payload.chat_text = text;
      try {
        const res = await fetch("/api/agents/synapse", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ contract: "SynapseAnalyze", payload }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error ?? "Synapse returned an error");
        setA(data.payload as SynapseAnalysis);
        setSource("agent");
        if (replay) setReplayKey(String(Date.now()));
      } catch (e) {
        setError(
          `Couldn't reach the Synapse agent (${String(e).slice(0, 80)}). Showing the saved sample run. ` +
            "Start it with: bash scripts/run-agent.sh synapse",
        );
      } finally {
        setBusy(false);
      }
    },
    [pri, corrections, chatText],
  );

  // On load, ask the live agent for a fresh run (the bundled snapshot is the offline fallback).
  useEffect(() => {
    const t = setTimeout(() => run({}, false), 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onSlider = (k: keyof Priorities, v: number) => {
    const next = { ...pri, [k]: v };
    setPri(next);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => run({ pri: next }), 250);
  };

  const onCorrect = (user_id: string, value: string, sentiment: number) => {
    const next = [...corrections.filter((c) => !(c.user_id === user_id && c.value === value)), { user_id, value, sentiment }];
    setCorrections(next);
    run({ corrections: next });
  };

  const onPaste = () => {
    const t = draft.trim();
    if (!t) return;
    setChatText(t);
    setCorrections([]);
    setPasteOpen(false);
    run({ chatText: t, corrections: [] }, true);
  };

  const onReset = () => {
    setChatText(null);
    setCorrections([]);
    setPri(DEFAULT_PRI);
    run({ chatText: null, corrections: [], pri: DEFAULT_PRI }, true);
  };

  const ids = useMemo(() => a.members.map((m) => m.user_id), [a]);
  const names = useMemo(() => Object.fromEntries(a.members.map((m) => [m.user_id, m.display_name])), [a]);
  const how = useMemo(() => Object.fromEntries(a.brief.consensus.inclusion.map((i) => [i.user_id, i.how_included])), [a]);
  const isSample = a.provenance.mode !== "live";

  return (
    <main className="min-h-dvh bg-neutral-950 text-white">
      <header className="sticky top-0 z-20 border-b border-white/5 bg-neutral-950/85 backdrop-blur px-4 sm:px-8 py-3 flex items-center gap-3">
        <Link href="/" className="text-sm font-black tracking-[0.3em] text-[#FF5A36]">JUMP</Link>
        <span className="text-sm font-bold">Synapse</span>
        <span className="hidden sm:inline text-sm text-neutral-500">what does the group actually want?</span>
        <div className="ml-auto flex items-center gap-2">
          {isSample && (
            <span className="rounded-full bg-amber-300/15 px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider text-amber-200">
              {a.provenance.mode === "mock" ? "Sample data" : "Mixed data"}
            </span>
          )}
          <span
            className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
              source === "agent" ? "bg-emerald-400/15 text-emerald-300" : "bg-white/5 text-neutral-400"
            }`}
            title={source === "agent" ? "Computed live by the Synapse uAgent" : "Bundled snapshot of a real Synapse run"}
          >
            {busy ? "thinking…" : source === "agent" ? "● agent live" : "○ offline snapshot"}
          </span>
        </div>
      </header>

      {error && <p className="mx-4 sm:mx-8 mt-3 rounded-2xl bg-rose-500/10 px-4 py-2 text-sm text-rose-200">{error}</p>}

      <div className="grid gap-6 px-4 sm:px-8 py-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <section className="space-y-3 min-w-0">
          <div className="flex items-center justify-between">
            <h1 className="text-lg font-black">
              {chatText ? "Your pasted chat" : "the group chat 🏔️"}
              <span className="ml-2 text-xs font-normal text-neutral-500">{a.messages.length} messages</span>
            </h1>
            <div className="flex gap-2">
              <button onClick={() => setPasteOpen((o) => !o)} className="rounded-full bg-white/10 px-3 py-1.5 text-xs font-semibold hover:bg-white/20">
                Paste your chat
              </button>
              {(chatText || corrections.length > 0) && (
                <button onClick={onReset} className="rounded-full bg-white/5 px-3 py-1.5 text-xs text-neutral-400 hover:bg-white/10">
                  Reset
                </button>
              )}
            </div>
          </div>
          {pasteOpen && (
            <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
              <textarea
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder={PASTE_HINT}
                rows={7}
                className="w-full rounded-2xl bg-neutral-900 p-3 text-sm ring-1 ring-white/10 focus:outline-none focus:ring-[#FF5A36]"
              />
              <div className="flex items-center justify-between gap-3">
                <p className="text-xs text-neutral-500">
                  &quot;Name: message&quot; lines or a WhatsApp export. Analyzed by your local agent; nothing is stored.
                </p>
                <button
                  onClick={onPaste}
                  disabled={busy || !draft.trim()}
                  className="shrink-0 rounded-full bg-[#FF5A36] px-4 py-1.5 text-sm font-bold text-neutral-950 disabled:opacity-40"
                >
                  Analyze
                </button>
              </div>
            </motion.div>
          )}
          <ChatReplay key={replayKey} messages={a.messages} names={names} ids={ids} />
        </section>

        <section className="space-y-5 min-w-0">
          <ConsensusCard a={a} />

          <div className="rounded-3xl bg-neutral-900/80 p-5 ring-1 ring-white/5 space-y-4">
            <div className="flex items-baseline justify-between">
              <p className="font-bold">What should the group optimize for?</p>
              <p className="text-xs text-neutral-500">re-runs Synapse live</p>
            </div>
            {(
              [
                ["majority", "Majority", "make the most people happy"],
                ["fairness", "Fairness", "lift whoever is least happy"],
                ["enthusiasm", "Enthusiasm", "go where the hype is"],
              ] as const
            ).map(([k, name, hint]) => (
              <label key={k} className="block">
                <div className="flex justify-between text-sm">
                  <span>
                    {name} <span className="text-neutral-500 text-xs">· {hint}</span>
                  </span>
                  <span className="tabular-nums text-neutral-400">{pri[k].toFixed(2)}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={pri[k]}
                  onChange={(e) => onSlider(k, Number(e.target.value))}
                  className="w-full accent-[#FF5A36]"
                />
              </label>
            ))}
          </div>

          <div>
            <p className="mb-2 text-xs uppercase tracking-[0.2em] text-neutral-500">How everyone is included · tap a chip to see why</p>
            <div className="grid gap-3 sm:grid-cols-2">
              {a.members.map((m) => (
                <MemberCard key={m.user_id} m={m} color={colorFor(m.user_id, ids)} how={how[m.user_id]} onCorrect={onCorrect} busy={busy} />
              ))}
            </div>
          </div>

          <p className="text-xs text-neutral-600">
            {a.provenance.generated_by} · {a.provenance.notes.slice(0, 2).join(" ")}
          </p>
        </section>
      </div>
    </main>
  );
}
