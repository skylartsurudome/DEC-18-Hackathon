"use client";

import { AnimatePresence, motion } from "motion/react";
import { Minus, Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { displayName, type DayReport, type WorkloadEstimate } from "./types";

export default function RevealCard({
  reveal, workloads, busy, onEdit,
}: {
  reveal: DayReport & { user_id: string };
  workloads: WorkloadEstimate[];
  busy: boolean;
  onEdit: (workloadId: string, hours: number) => void;
}) {
  const [flipped, setFlipped] = useState(false);
  const name = displayName(reveal.user_id);
  const day = new Date(`${reveal.date}T12:00:00-08:00`).toLocaleDateString("en-US", { timeZone: "America/Los_Angeles", weekday: "long" });
  const total = reveal.looked_free_hours || 8;
  return (
    <div className="space-y-4">
      <button type="button" onClick={() => setFlipped((f) => !f)} className="w-full text-left [perspective:1200px]" aria-label="Flip the card">
        <motion.div animate={{ rotateY: flipped ? 180 : 0 }} transition={{ type: "spring", stiffness: 120, damping: 16 }}
          className="relative h-64 sm:h-56 [transform-style:preserve-3d]">
          <div className="absolute inset-0 rounded-2xl bg-neutral-100 text-neutral-900 p-6 [backface-visibility:hidden] flex flex-col justify-between">
            <div className="text-xs uppercase tracking-[0.25em] text-neutral-500">{name}&apos;s calendar app</div>
            <div>
              <div className="text-5xl sm:text-6xl font-black">{reveal.looked_free_hours} hours</div>
              <div className="text-xl font-semibold text-neutral-600">free on {day}, {reveal.frame[0]}–{reveal.frame[1]}</div>
            </div>
            <div className="text-sm text-neutral-500">Nothing scheduled. Wide open?&nbsp;<span className="font-semibold text-[#FF5A36]">Tap to see what Ordinal sees →</span></div>
          </div>
          <div className="absolute inset-0 rounded-2xl bg-[#FF5A36] text-black p-6 [backface-visibility:hidden] [transform:rotateY(180deg)] flex flex-col justify-between">
            <div className="text-xs uppercase tracking-[0.25em] text-black/70">What Ordinal sees</div>
            <div>
              <div className="text-5xl sm:text-6xl font-black">~{reveal.genuinely_free_hours} hours</div>
              <div className="text-xl font-semibold">genuinely free on {day}</div>
            </div>
            <div className="space-y-1.5">
              <div className="flex h-3 rounded-full overflow-hidden bg-black/20">
                {reveal.breakdown.map((b) => (
                  <div key={b.label} className="bg-black/80 border-r border-[#FF5A36]" style={{ width: `${(b.hours / total) * 100}%` }} title={b.label} />
                ))}
              </div>
              <div className="text-sm font-medium">
                {reveal.breakdown.map((b) => `${b.label} ${b.hours} h`).join(" · ")} · free {reveal.genuinely_free_hours} h
              </div>
            </div>
          </div>
        </motion.div>
      </button>
      <AnimatePresence>
        {flipped && (
          <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="rounded-2xl border border-white/10 bg-neutral-900 p-4 space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-neutral-200">
              <Pencil className="size-4" /> Why: {name}&apos;s invisible workload (tap ± to correct an estimate)
            </div>
            {workloads.map((w) => {
              const due = new Date(w.due_at).toLocaleDateString("en-US", { timeZone: "America/Los_Angeles", weekday: "short", month: "short", day: "numeric" });
              return (
                <div key={w.workload_id} className="flex items-center justify-between gap-3 text-sm">
                  <div className="min-w-0">
                    <span className="font-semibold">{w.label}</span>
                    <span className="text-neutral-400"> · due {due}</span>
                    <span className={`ml-2 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${w.confirmed ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300"}`}>
                      {w.status}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button type="button" disabled={busy} onClick={() => onEdit(w.workload_id, Math.max(0, w.base_hours - 1))} className="rounded-md bg-neutral-800 p-1 disabled:opacity-40" aria-label="One hour less"><Minus className="size-3.5" /></button>
                    <span className="w-14 text-center tabular-nums font-semibold">{w.hours} h</span>
                    <button type="button" disabled={busy} onClick={() => onEdit(w.workload_id, w.base_hours + 1)} className="rounded-md bg-neutral-800 p-1 disabled:opacity-40" aria-label="One hour more"><Plus className="size-3.5" /></button>
                  </div>
                </div>
              );
            })}
            <p className="text-xs text-neutral-500">
              Estimated = Ordinal&apos;s guess (heuristic + history, plus an uncertainty buffer). Confirmed = the user set it.
              Work is placed backwards from each deadline; the day before an exam stays protected.
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
