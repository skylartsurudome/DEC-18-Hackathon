"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import type { MessageInsight } from "./types";
import { label } from "./types";

const INTENT_STYLE: Record<string, string> = {
  committed: "bg-emerald-400/15 text-emerald-300",
  strong: "bg-[#FF5A36]/15 text-[#FF8A6E]",
  tentative: "bg-amber-300/10 text-amber-200",
  joke: "bg-violet-400/15 text-violet-200",
  casual: "bg-white/5 text-neutral-400",
};

const COLORS = ["#FF5A36", "#4FD1C5", "#F6C344", "#A78BFA", "#60A5FA", "#F472B6", "#34D399", "#FB923C"];

export function colorFor(id: string, ids: string[]) {
  const i = Math.max(0, ids.indexOf(id));
  return COLORS[i % COLORS.length];
}

export function ChatReplay({
  messages,
  names,
  ids,
}: {
  messages: MessageInsight[];
  names: Record<string, string>;
  ids: string[];
}) {
  // remount (key) to replay from the start
  const [shown, setShown] = useState(0);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const t = setInterval(() => setShown((n) => (n >= messages.length ? n : n + 1)), 140);
    return () => clearInterval(t);
  }, [messages.length]);

  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight, behavior: "smooth" });
  }, [shown]);

  const dayOf = (m: MessageInsight) =>
    m.sent_at ? new Date(m.sent_at).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "";
  return (
    <div ref={box} className="h-[52dvh] lg:h-[calc(100dvh-13rem)] overflow-y-auto pr-2 space-y-2 scroll-smooth">
      <AnimatePresence initial={false}>
        {messages.slice(0, shown).map((m, i) => {
          const day = dayOf(m);
          const header = i === 0 || dayOf(messages[i - 1]) !== day ? day : "";
          const opts = Object.entries(m.options).filter(([, v]) => Math.abs(v) >= 0.3);
          return (
            <motion.div
              key={m.message_id}
              initial={{ opacity: 0, y: 12, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ type: "spring", stiffness: 380, damping: 30 }}
            >
              {header && <p className="text-center text-[11px] uppercase tracking-widest text-neutral-500 py-2">{header}</p>}
              <div className="flex gap-2 items-end">
                <div
                  className="size-7 shrink-0 rounded-full grid place-items-center text-xs font-black text-neutral-950"
                  style={{ background: colorFor(m.sender_id, ids) }}
                  aria-hidden
                >
                  {(names[m.sender_id] ?? "?").slice(0, 1)}
                </div>
                <div
                  className={`relative max-w-[85%] rounded-2xl rounded-bl-md px-3.5 py-2 ${
                    m.is_trigger ? "bg-[#FF5A36] text-neutral-950 ring-4 ring-[#FF5A36]/30" : "bg-neutral-800/80"
                  }`}
                >
                  <p className={`text-[11px] font-bold ${m.is_trigger ? "text-neutral-900" : "text-neutral-400"}`}>
                    {names[m.sender_id] ?? m.sender_id}
                    {m.is_trigger && <span className="ml-2 uppercase tracking-wider">· planning trigger</span>}
                  </p>
                  {m.inspiration && (
                    <p className="mt-1 mb-1 rounded-lg bg-black/30 px-2 py-1 text-xs text-neutral-300 line-clamp-2">
                      🔗 {m.inspiration}
                    </p>
                  )}
                  <p className="text-[15px] leading-snug">{m.text}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${INTENT_STYLE[m.intent]}`}>
                      {m.intent}
                    </span>
                    {opts.map(([k, v]) => (
                      <span
                        key={k}
                        className={`rounded-full px-2 py-0.5 text-[10px] ${
                          v > 0 ? "bg-emerald-400/10 text-emerald-300" : "bg-rose-400/10 text-rose-300"
                        } ${m.is_trigger ? "!bg-black/20 !text-neutral-900" : ""}`}
                      >
                        {label(k)} {v > 0 ? "+" : "−"}
                      </span>
                    ))}
                  </div>
                  {m.reactions.length > 0 && (
                    <div className="absolute -bottom-2.5 right-2 rounded-full bg-neutral-900 px-1.5 text-xs ring-1 ring-white/10">
                      {m.reactions.join("")}
                    </div>
                  )}
                </div>
              </div>
            </motion.div>
          );
        })}
      </AnimatePresence>
      {shown < messages.length && <p className="text-xs text-neutral-500 pl-9 animate-pulse">Synapse is reading…</p>}
    </div>
  );
}
