"use client";

// Replays the REAL SimulationResult: every dot is one evaluated configuration, in generation order.
// Feasible plans land by cost (x) and satisfaction (y); rejected ones drop into a lane colored by reason.
import { useEffect, useMemo, useRef, useState } from "react";
import { LABELS, REASON_COLORS, REASON_TEXT, money } from "./format";
import type { CompactRun, Ranked } from "./types";

const REPLAY_MS = 3600;
const SIGNAL = "#FF5A36";
const GLACIER = "#6CC4E8";

type Props = {
  run: CompactRun; selected: Ranked["label"]; onSelect: (l: Ranked["label"]) => void;
  /** "h2" when the page has its own h1 (the plan page). */
  heading?: "h1" | "h2";
  /** Configurations over someone's budget that were left off the chart (real groups keep budgets private). */
  hiddenPoints?: number;
};

const COUNT_WORDS = ["None", "One", "Two", "Three"];

export default function SimulationReplay({ run, selected, onSelect, heading = "h1", hiddenPoints = 0 }: Props) {
  const Heading = heading;
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(0);
  const [width, setWidth] = useState(640);
  const [replayKey, setReplayKey] = useState(0);
  const { points, reasons, picks, plan } = run;
  const sim = plan.simulation;
  const total = points.length;

  const geo = useMemo(() => {
    const costs = points.filter((p) => p[0] > 0).map((p) => p[0]);
    const maxX = Math.ceil((Math.max(...costs, 100) * 1.04) / 50) * 50;
    const feas = points.filter((p) => p[2] === 1);
    const ys = feas.map((p) => p[1]);
    const minY = Math.max(0, Math.floor((Math.min(...ys, 0.5) - 0.05) * 10) / 10);
    const maxY = Math.min(1, Math.ceil((Math.max(...ys, 0.6) + 0.03) * 10) / 10);
    // efficient frontier: highest satisfaction available at or below each cost
    const sorted = [...feas].sort((a, b) => a[0] - b[0]);
    const frontier: [number, number][] = [];
    let best = -1;
    for (const p of sorted) if (p[1] > best) { best = p[1]; frontier.push([p[0], p[1]]); }
    return { maxX, minY, maxY, frontier };
  }, [points]);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(300, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    let t0 = -1;
    const tick = (t: number) => {
      if (t0 < 0) t0 = t;
      const f = reduce ? 1 : Math.min(1, (t - t0) / REPLAY_MS);
      setShown(Math.round(total * (1 - Math.pow(1 - f, 2))));
      if (f < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [total, replayKey]);

  // Bottom band, top to bottom: price ticks, the axis title, the rejected lane's label, the lane.
  const H = Math.round(Math.min(480, Math.max(300, width * 0.74)));
  const pad = { l: 44, r: 14, t: 26, b: 104 };
  const plotH = H - pad.t - pad.b;
  const laneY = H - 26;
  const x = (v: number) => pad.l + (v / geo.maxX) * (width - pad.l - pad.r);
  const y = (v: number) => pad.t + (1 - (v - geo.minY) / (geo.maxY - geo.minY)) * plotH;
  const done = shown >= total;

  useEffect(() => {
    const c = canvasRef.current;
    if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    c.width = width * dpr; c.height = H * dpr;
    const g = c.getContext("2d")!;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, width, H);
    // grid
    g.strokeStyle = "rgba(139,151,165,0.14)"; g.lineWidth = 1;
    g.fillStyle = "#8B97A5"; g.font = "11px var(--font-geist-sans), sans-serif";
    for (let v = 0; v <= geo.maxX; v += geo.maxX > 600 ? 200 : 100) {
      g.beginPath(); g.moveTo(x(v), pad.t); g.lineTo(x(v), pad.t + plotH); g.stroke();
      g.fillText(money(v), x(v) - 12, pad.t + plotH + 16);
    }
    for (let v = geo.minY; v <= geo.maxY + 1e-9; v += 0.1) {
      g.beginPath(); g.moveTo(pad.l, y(v)); g.lineTo(width - pad.r, y(v)); g.stroke();
      g.fillText(`${Math.round(v * 100)}%`, 6, y(v) + 4);
    }
    // rejected lane
    g.fillStyle = "rgba(139,151,165,0.08)";
    g.fillRect(pad.l, laneY - 10, width - pad.l - pad.r, 20);
    const recent = Math.max(0, shown - Math.ceil(total / 40));
    for (let i = 0; i < shown; i++) {
      const p = points[i];
      if (p[2] === 1) {
        g.fillStyle = i >= recent && !done ? "rgba(238,242,245,0.9)" : "rgba(108,196,232,0.42)";
        g.fillRect(x(p[0]) - 1.2, y(p[1]) - 1.2, 2.4, 2.4);
      } else if (p[0] > 0) {
        const col = REASON_COLORS[p[3] % REASON_COLORS.length];
        g.globalAlpha = i >= recent && !done ? 0.9 : 0.28;
        g.fillStyle = col;
        const jitter = ((i * 9301 + 49297) % 233280) / 233280 - 0.5;
        g.fillRect(x(p[0]) - 1, laneY + jitter * 14 - 1, 2, 2);
        g.globalAlpha = 1;
      }
    }
    if (done) {
      g.strokeStyle = "rgba(238,242,245,0.55)"; g.lineWidth = 1.5; g.setLineDash([4, 4]);
      g.beginPath();
      geo.frontier.forEach(([fx, fy], i) => (i ? g.lineTo(x(fx), y(fy)) : g.moveTo(x(fx), y(fy))));
      g.stroke(); g.setLineDash([]);
    }
  }, [shown, width, H, points, geo, done, total]); // eslint-disable-line react-hooks/exhaustive-deps

  const pruned = points.filter((p) => p[0] === 0 && p[2] === 0).length;
  const seenReject = points.slice(0, shown).filter((p) => p[2] === 0).length;
  const seenFeas = shown - seenReject;

  return (
    <section aria-labelledby="sim-title" className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Heading id="sim-title" className="font-display text-[clamp(2.4rem,7vw,4.6rem)] font-[800] leading-[0.92] tracking-[-0.02em] [font-stretch:125%]">
            {shown.toLocaleString()}
            <span className="block text-[0.42em] font-[600] tracking-normal text-[#8B97A5] [font-stretch:100%]">
              {done ? `trips simulated. ${COUNT_WORDS[plan.recommendations.length] ?? plan.recommendations.length} made it.` : "trips simulated so far"}
            </span>
          </Heading>
        </div>
        <dl className="grid grid-cols-3 gap-x-6 text-right tabular-nums">
          <div><dt className="text-xs text-[#8B97A5]">Rejected</dt><dd className="text-xl font-semibold">{seenReject.toLocaleString()}</dd></div>
          <div><dt className="text-xs text-[#8B97A5]">Feasible</dt><dd className="text-xl font-semibold text-[#6CC4E8]">{seenFeas.toLocaleString()}</dd></div>
          <div><dt className="text-xs text-[#8B97A5]">Stress-tested</dt><dd className="text-xl font-semibold">{done ? sim.shortlisted : "…"}</dd></div>
        </dl>
      </div>

      <div ref={wrapRef} className="relative">
        <canvas ref={canvasRef} style={{ width, height: H }} className="block" role="img"
          aria-label={`Scatterplot of ${total} evaluated trip configurations: cost of the highest individual share versus group satisfaction. ${sim.feasible} feasible, ${sim.rejected} rejected.`} />
        <span className="pointer-events-none absolute left-11 top-0 text-xs text-[#8B97A5]">Group satisfaction</span>
        <span className="pointer-events-none absolute right-4 text-xs text-[#8B97A5]" style={{ top: pad.t + plotH + 24 }}>Highest individual share</span>
        <span className="pointer-events-none absolute left-11 text-xs text-[#8B97A5]" style={{ top: laneY - 30 }}>Rejected by a hard constraint</span>
        {done && (Object.entries(picks) as [Ranked["label"], number][]).map(([label, idx]) => {
          const p = points[idx];
          if (!p) return null;
          const on = label === selected;
          const flip = x(p[0]) > width * 0.7;   // near the right edge: label on the left of the dot
          return (
            <button key={label} type="button" onClick={() => onSelect(label)}
              className="absolute -translate-x-1/2 -translate-y-1/2 animate-[pop_420ms_cubic-bezier(.2,1.4,.4,1)_both] rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              style={{ left: x(p[0]), top: y(p[1]) }} aria-pressed={on} aria-label={`${LABELS[label]}: ${money(p[0])} highest share, ${Math.round(p[1] * 100)}% satisfaction`}>
              <span className="block size-4 rounded-full border-2" style={{ borderColor: SIGNAL, background: on ? SIGNAL : "#0D1117" }} />
              <span className={`absolute ${flip ? "right-5" : "left-5"} top-1/2 -translate-y-1/2 whitespace-nowrap rounded-md px-1.5 py-0.5 text-xs font-semibold ${on || width >= 640 ? "" : "sr-only"}`}
                style={{ background: on ? SIGNAL : "rgba(13,17,23,0.85)", color: on ? "#0D1117" : SIGNAL }}>{LABELS[label]}</span>
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap items-start justify-between gap-4 text-sm">
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[#8B97A5]">
          <li className="flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: GLACIER }} />Feasible {sim.feasible.toLocaleString()}</li>
          {reasons.map((r, i) => {
            const n = sim.rejection_reasons[r] ?? 0;
            return (
              <li key={r} className="flex items-center gap-1.5">
                <span className="size-2 rounded-sm" style={{ background: REASON_COLORS[i % REASON_COLORS.length] }} />
                {REASON_TEXT[r] ?? r.replace(/_/g, " ")} {n.toLocaleString()}
              </li>
            );
          })}
        </ul>
        <button type="button" onClick={() => setReplayKey((k) => k + 1)} className="rounded-full border border-[#2A3340] px-3 py-1 text-[#EEF2F5] hover:border-[#8B97A5] focus-visible:outline-2 focus-visible:outline-white">
          Replay
        </button>
      </div>
      <p className="text-sm text-[#8B97A5] max-w-[68ch]">
        Evaluated {sim.generated.toLocaleString()} configurations in {(sim.duration_ms / 1000).toFixed(1)} s. This
        animation replays the actual results, in the order they were generated. {pruned.toLocaleString()} were ruled
        out on logistics before costing and aren&apos;t plotted; the dashed line is the best satisfaction available at each price.
        {hiddenPoints > 0 && ` ${hiddenPoints.toLocaleString()} more were over someone's budget; they're counted but not plotted, so the chart can't hint at anyone's limit.`}
      </p>
    </section>
  );
}
