"use client";

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { MemberAnalysis, SignalChip } from "./types";

const STANCE: Record<string, string> = {
  enthusiastic: "text-emerald-300",
  interested: "text-sky-300",
  tentative: "text-amber-200",
  neutral: "text-neutral-400",
  unlikely: "text-rose-300",
  declined: "text-rose-400",
  unknown: "text-neutral-500",
};

function chipText(c: SignalChip) {
  if (c.kind === "preference") return `${c.label} ${c.value > 0 ? "+" : "−"}`;
  return c.label;
}

function chipStyle(c: SignalChip) {
  if (c.kind === "budget") return "bg-amber-300/10 text-amber-200 ring-amber-300/30";
  if (c.kind === "blocker") return "bg-sky-400/10 text-sky-200 ring-sky-400/30";
  if (c.kind === "logistics") return "bg-violet-400/10 text-violet-200 ring-violet-400/30";
  return c.value > 0 ? "bg-emerald-400/10 text-emerald-200 ring-emerald-400/30" : "bg-rose-400/10 text-rose-200 ring-rose-400/30";
}

export function MemberCard({
  m,
  color,
  how,
  onCorrect,
  busy,
}: {
  m: MemberAnalysis;
  color: string;
  how?: string;
  onCorrect: (userId: string, value: string, sentiment: number) => void;
  busy: boolean;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const selected = m.chips.find((c) => c.key === open);
  return (
    <motion.div layout className="rounded-3xl bg-neutral-900/80 p-4 ring-1 ring-white/5">
      <div className="flex items-center gap-3">
        <div className="size-10 rounded-full grid place-items-center font-black text-neutral-950" style={{ background: color }}>
          {m.display_name.slice(0, 1)}
        </div>
        <div className="min-w-0 flex-1">
          <p className="font-bold leading-tight">{m.display_name}</p>
          <p className={`text-xs ${STANCE[m.stance] ?? "text-neutral-400"}`}>
            {m.stance}
            {m.conditions.length > 0 && <span className="text-neutral-500"> · {m.conditions[0]}</span>}
          </p>
        </div>
        <div className="text-right">
          <motion.p key={m.satisfaction} initial={{ scale: 1.3 }} animate={{ scale: 1 }} className="text-xl font-black tabular-nums">
            {m.satisfaction.toFixed(2)}
          </motion.p>
          <p className="text-[10px] uppercase tracking-wider text-neutral-500">satisfaction</p>
        </div>
      </div>
      <div className="mt-2 h-1.5 rounded-full bg-white/5 overflow-hidden">
        <motion.div
          className="h-full rounded-full"
          style={{ background: color }}
          animate={{ width: `${Math.round(m.satisfaction * 100)}%` }}
          transition={{ type: "spring", stiffness: 120, damping: 20 }}
        />
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {m.chips.map((c) => (
          <button
            key={c.key}
            onClick={() => setOpen(open === c.key ? null : c.key)}
            className={`rounded-full px-2.5 py-1 text-xs ring-1 transition active:scale-95 ${chipStyle(c)} ${
              open === c.key ? "ring-2" : ""
            }`}
          >
            {c.corrected && "✎ "}
            {chipText(c)}
          </button>
        ))}
        {m.chips.length === 0 && <p className="text-xs text-neutral-500">No clear signals yet.</p>}
      </div>
      <AnimatePresence>
        {selected && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="mt-3 rounded-2xl bg-black/40 p-3 space-y-2 text-sm">
              <p className="text-[11px] uppercase tracking-wider text-neutral-500">Why Synapse thinks this</p>
              {selected.evidence.length === 0 && <p className="text-neutral-400">From their profile.</p>}
              {selected.evidence.map((e, i) => (
                <p key={i} className="text-neutral-300">
                  <span className="text-neutral-500 text-xs mr-1">{e.source_type.replace("_", " ")}</span>“{e.quote ?? e.source_id}”
                </p>
              ))}
              {selected.kind === "preference" && (
                <div className="flex gap-2 pt-1">
                  <button
                    disabled={busy}
                    onClick={() => onCorrect(m.user_id, selected.key, selected.value > 0 ? -0.8 : 0.8)}
                    className="rounded-full bg-white/10 px-3 py-1 text-xs font-semibold hover:bg-white/20 disabled:opacity-50"
                  >
                    {selected.value > 0 ? "Actually, not into this" : "Actually, I'm into this"}
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => onCorrect(m.user_id, selected.key, 0)}
                    className="rounded-full bg-white/5 px-3 py-1 text-xs text-neutral-400 hover:bg-white/10 disabled:opacity-50"
                  >
                    Don&apos;t care
                  </button>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      {how && <p className="mt-3 text-xs text-neutral-400 leading-relaxed">{how.replace(/^[^:]+:\s*/, "")}</p>}
    </motion.div>
  );
}
