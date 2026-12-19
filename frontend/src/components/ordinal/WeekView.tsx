"use client";

import { displayName, PERSON_COLORS, TZ, type Person, type Window } from "./types";

const STYLE: Record<string, React.CSSProperties> = {
  free: { background: "rgba(74, 222, 128, 0.85)" },
  busy: { background: "#737373" },
  sleep: { background: "#1f1f1f" },
  flexible: { background: "repeating-linear-gradient(135deg,#525252 0 4px,#3a3a3a 4px 8px)" },
  protected: { background: "repeating-linear-gradient(135deg,#6366f1 0 5px,#4338ca 5px 10px)" },
  reserved: { background: "repeating-linear-gradient(135deg,#f59e0b 0 5px,#b45309 5px 10px)" },
};

const LEGEND: [string, string][] = [
  ["free", "Genuinely free"],
  ["reserved", "Invisible workload (Ordinal's estimate)"],
  ["protected", "Protected study time"],
  ["busy", "Busy (public reason only)"],
  ["flexible", "Flexible"],
  ["sleep", "Sleep"],
];

export default function WeekView({
  people, first, last, best,
}: { people: Person[]; first: string; last: string; best?: Window }) {
  const t0 = new Date(`${first}T00:00:00-08:00`).getTime();
  const t1 = new Date(`${last}T00:00:00-08:00`).getTime() + 24 * 3600e3;
  const pct = (iso: string) => Math.max(0, Math.min(100, ((new Date(iso).getTime() - t0) / (t1 - t0)) * 100));
  const days: string[] = [];
  for (let t = t0; t < t1; t += 24 * 3600e3) {
    days.push(new Date(t + 12 * 3600e3).toLocaleDateString("en-US", { timeZone: TZ, weekday: "short", month: "short", day: "numeric" }));
  }
  return (
    <div className="space-y-3">
      <div className="overflow-x-auto -mx-4 px-4 pb-2">
        <div className="min-w-[760px]">
          <div className="grid grid-cols-[72px_1fr] gap-2">
            <div />
            <div className="relative h-6 text-[11px] text-neutral-400">
              {days.map((d, i) => (
                <span key={d} className="absolute top-0" style={{ left: `${(i / days.length) * 100}%` }}>
                  {d}
                </span>
              ))}
            </div>
            {people.map((p) => (
              <Row key={p.user_id} p={p} pct={pct} best={best} />
            ))}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-neutral-400">
        {LEGEND.map(([k, label]) => (
          <span key={k} className="inline-flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-sm" style={STYLE[k]} />
            {label}
          </span>
        ))}
        {best && (
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-sm border-2 border-[#FF5A36]" /> Best window
          </span>
        )}
      </div>
    </div>
  );
}

function Row({ p, pct, best }: { p: Person; pct: (iso: string) => number; best?: Window }) {
  return (
    <>
      <div className="flex items-center gap-2 text-sm font-semibold">
        <span className="inline-block size-2.5 rounded-full" style={{ background: PERSON_COLORS[p.user_id] ?? "#aaa" }} />
        {displayName(p.user_id)}
      </div>
      <div className="relative h-9 rounded-md overflow-hidden bg-neutral-900">
        {p.timeline.map((s, i) => {
          const left = pct(s.start);
          const width = pct(s.end) - left;
          if (width <= 0) return null;
          const tip = `${s.status === "reserved" ? "Invisible workload: " : ""}${s.label || s.status}`;
          return (
            <div key={i} title={tip} className="absolute top-0 bottom-0 border-r border-black/40" style={{ left: `${left}%`, width: `${width}%`, ...STYLE[s.status] }}>
              {width > 7 && s.label && (
                <span className="absolute inset-0 flex items-center px-1.5 text-[10px] font-semibold text-black/80 truncate">
                  {s.label}
                </span>
              )}
            </div>
          );
        })}
        {best && (
          <div className="absolute top-0 bottom-0 border-2 border-[#FF5A36] rounded-sm pointer-events-none" style={{ left: `${pct(best.start)}%`, width: `${pct(best.end) - pct(best.start)}%` }} />
        )}
        {[1, 2, 3].map((d) => (
          <div key={d} className="absolute top-0 bottom-0 w-px bg-white/20" style={{ left: `${(d / 4) * 100}%` }} />
        ))}
      </div>
    </>
  );
}
