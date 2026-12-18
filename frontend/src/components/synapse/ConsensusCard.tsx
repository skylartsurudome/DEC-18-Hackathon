"use client";

import { AnimatePresence, motion } from "motion/react";
import type { SynapseAnalysis } from "./types";
import { label } from "./types";

function Meter({ name, value }: { name: string; value: number }) {
  return (
    <div>
      <div className="flex justify-between text-xs text-neutral-400">
        <span>{name}</span>
        <motion.span key={value} initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} className="font-bold text-white tabular-nums">
          {value.toFixed(2)}
        </motion.span>
      </div>
      <div className="mt-1 h-2 rounded-full bg-white/10 overflow-hidden">
        <motion.div
          className="h-full rounded-full bg-[#FF5A36]"
          animate={{ width: `${Math.round(value * 100)}%` }}
          transition={{ type: "spring", stiffness: 120, damping: 20 }}
        />
      </div>
    </div>
  );
}

export function ConsensusCard({ a }: { a: SynapseAnalysis }) {
  const b = a.brief;
  const best = a.alternatives[0];
  const dest = b.destination_candidates[0];
  return (
    <div className="rounded-[2rem] bg-gradient-to-br from-[#FF5A36] to-[#c2381a] p-[1px] shadow-2xl shadow-[#FF5A36]/20">
      <div className="rounded-[calc(2rem-1px)] bg-neutral-950/95 p-5 sm:p-6 space-y-5">
        <div className="space-y-2">
          <p className="text-xs uppercase tracking-[0.25em] text-[#FF8A6E]">The group wants</p>
          <AnimatePresence mode="wait">
            <motion.h2
              key={best?.label ?? b.title}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="text-3xl sm:text-4xl font-black leading-[1.05]"
            >
              {dest ? dest.name : "Your group's plan"}
              <span className="block text-neutral-300 text-2xl sm:text-3xl font-extrabold">
                {best ? best.core.map(label).join(" + ") : b.title}
              </span>
            </motion.h2>
          </AnimatePresence>
          {best && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {best.core.map((c) => (
                <span key={c} className="rounded-full bg-[#FF5A36] px-3 py-1 text-xs font-bold text-neutral-950">
                  {label(c)}
                </span>
              ))}
              {best.optional.map((c) => (
                <span key={c} className="rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-[#FF5A36]/60 text-[#FFB4A1]">
                  optional · {label(c)}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Meter name="Average satisfaction" value={b.consensus.mean_satisfaction} />
          <Meter name="Lowest (nobody left behind)" value={b.consensus.min_satisfaction} />
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          {b.budget.per_person_hard_max != null && (
            <span className="rounded-full bg-amber-300/10 px-3 py-1 text-amber-200">
              hard cap ${b.budget.per_person_hard_max.toFixed(0)}/person
              {b.budget.per_person_soft_max != null && ` · ideally $${b.budget.per_person_soft_max.toFixed(0)}`}
            </span>
          )}
          <span className="rounded-full bg-white/5 px-3 py-1 text-neutral-300">confidence {(b.confidence * 100).toFixed(0)}%</span>
          <span className="rounded-full bg-white/5 px-3 py-1 text-neutral-300">intent: {b.intent.intent_strength}</span>
          <span className="rounded-full bg-white/5 px-3 py-1 text-neutral-300">
            {a.evaluated_bundles} bundles · {a.filtered_bundles} ruled out
          </span>
        </div>

        <p className="text-sm text-neutral-300 leading-relaxed">{b.consensus.explanation}</p>

        {b.forgotten_plans.length > 0 && (
          <div className="rounded-2xl bg-sky-400/10 p-4 text-sm text-sky-100">
            <p className="text-[11px] uppercase tracking-wider text-sky-300 mb-1">Still on the list</p>
            {b.forgotten_plans[0]}
          </div>
        )}

        {b.unresolved_questions.length > 0 && (
          <div className="space-y-1">
            <p className="text-[11px] uppercase tracking-wider text-neutral-500">Open questions</p>
            {b.unresolved_questions.map((q) => (
              <p key={q} className="text-sm text-neutral-300">· {q}</p>
            ))}
          </div>
        )}

        {a.alternatives.length > 1 && (
          <div className="space-y-1.5">
            <p className="text-[11px] uppercase tracking-wider text-neutral-500">Runner-up bundles</p>
            {a.alternatives.slice(1, 4).map((alt) => (
              <div key={alt.label} className="flex items-center justify-between gap-3 text-xs text-neutral-400">
                <span className="truncate">{alt.label}</span>
                <span className="tabular-nums shrink-0">
                  avg {alt.mean_satisfaction.toFixed(2)} · min {alt.min_satisfaction.toFixed(2)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
