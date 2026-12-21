"use client";

import { motion } from "motion/react";
import { Sparkles } from "lucide-react";
import { displayName, fmtWhen, PERSON_COLORS, type Window } from "./types";

export default function WindowCards({ windows, modifications }: { windows: Window[]; modifications: string[] }) {
  return (
    <div className="space-y-3">
      {windows.map((w, i) => (
        <motion.div key={w.window_id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.12 }}
          className={`rounded-2xl p-4 space-y-2 ${w.rank === 1 ? "bg-[#FF5A36] text-black" : "bg-neutral-900 border border-white/10"}`}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className={`text-xs font-bold uppercase tracking-widest ${w.rank === 1 ? "text-black/70" : "text-neutral-400"}`}>
                #{w.rank} {w.rank === 1 ? "· best window" : ""}
              </div>
              <div className="text-lg sm:text-xl font-black leading-tight">{fmtWhen(w.start)} → {fmtWhen(w.end)}</div>
            </div>
            <div className="text-right shrink-0">
              <div className="text-2xl font-black tabular-nums">{Math.round(w.feasibility_score * 100)}</div>
              <div className={`text-[10px] uppercase ${w.rank === 1 ? "text-black/70" : "text-neutral-500"}`}>score · conf {Math.round(w.confidence * 100)}%</div>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {w.participants_available.map((u) => (
              <span key={u} className="inline-flex items-center gap-1 rounded-full bg-black/80 px-2 py-0.5 text-xs font-semibold text-white">
                <span className="size-2 rounded-full" style={{ background: PERSON_COLORS[u] ?? "#aaa" }} />{displayName(u)}
              </span>
            ))}
            {w.participants_unavailable.map((c) => (
              <span key={c.user_id} className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs ${w.rank === 1 ? "bg-black/20" : "bg-neutral-800 text-neutral-400"}`} title={c.public_reason}>
                <span className="line-through decoration-2">{displayName(c.user_id)}</span> · {c.public_reason}
              </span>
            ))}
          </div>
          <p className={`text-sm ${w.rank === 1 ? "text-black/85" : "text-neutral-300"}`}>{w.explanation}</p>
        </motion.div>
      ))}
      {modifications.length > 0 && (
        <div className="rounded-2xl border border-dashed border-[#FF5A36]/60 p-4 text-sm space-y-1">
          <div className="flex items-center gap-2 font-semibold text-[#FF8A6B]"><Sparkles className="size-4" /> Smallest change that adds people</div>
          {modifications.map((m) => <p key={m} className="text-neutral-200">{m}</p>)}
        </div>
      )}
    </div>
  );
}
