"use client";

import { motion } from "motion/react";
import { Bot, Check, MessageSquareReply, X } from "lucide-react";
import { displayName, PERSON_COLORS, shortAddr, type Step } from "./types";

const ICON = { reject: X, counter: MessageSquareReply, accept: Check, propose: Bot, info: Bot } as const;
const TONE: Record<Step["action"], string> = {
  reject: "text-red-300",
  counter: "text-amber-300",
  accept: "text-emerald-300",
  propose: "text-[#FF8A6B]",
  info: "text-neutral-400",
};

export default function NegotiationLog({
  steps, agents, live, runKey,
}: { steps: Step[]; agents: Record<string, string>; live: boolean; runKey: number }) {
  const byAddr = Object.fromEntries(Object.entries(agents).map(([u, a]) => [a, u]));
  const who = (actor: string) => {
    if (actor === "ordinal") return { name: "Ordinal", sub: "coordinator", color: "#FF5A36" };
    const uid = byAddr[actor] ?? (actor.startsWith("personal-agent:") ? actor.split(":")[1] : actor);
    return {
      name: `${displayName(uid)}'s agent`,
      sub: actor.startsWith("agent1") ? shortAddr(actor) : live ? "personal agent" : "in-process personal agent",
      color: PERSON_COLORS[uid] ?? "#999",
    };
  };
  const shown = steps.filter((s) => s.action !== "info" || s.actor === "ordinal");
  return (
    <ol className="space-y-1.5 max-h-[460px] overflow-y-auto pr-1">
      {shown.map((s, i) => {
        const w = who(s.actor);
        const Icon = ICON[s.action];
        return (
          <motion.li key={`${runKey}-${i}`} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }}
            transition={{ delay: Math.min(i * 0.07, 3.5) }}
            className="flex items-start gap-2.5 rounded-xl bg-neutral-900/80 px-3 py-2 text-sm">
            <span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-full text-[11px] font-black text-black" style={{ background: w.color }}>
              {w.name[0]}
            </span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-semibold">{w.name}</span>
                <span className="font-mono text-[10px] text-neutral-500">{w.sub}</span>
                <span className={`inline-flex items-center gap-1 text-xs font-bold uppercase ${TONE[s.action]}`}>
                  <Icon className="size-3" /> {s.action}
                </span>
                <span className="text-[10px] text-neutral-600">round {s.round}</span>
              </div>
              <div className="text-neutral-300">{s.public_reason}</div>
            </div>
          </motion.li>
        );
      })}
    </ol>
  );
}
