"use client";

import { useState } from "react";

const KEYS: [string, string][] = [
  ["preference", "What people want"], ["value", "Value for money"], ["fairness", "Nobody left out"],
  ["logistics", "Easy logistics"], ["availability", "Everyone can come"], ["weather", "Good weather"],
  ["convenience", "Convenience"], ["resilience", "Holds up if things go wrong"],
];

type Props = { weights: Record<string, number>; onRun: (w: Record<string, number>) => Promise<void>; disabled?: string | null; running: boolean };

export default function WeightTuner({ weights, onRun, disabled, running }: Props) {
  const [w, setW] = useState<Record<string, number>>(() => Object.fromEntries(KEYS.map(([k]) => [k, Math.round((weights[k] ?? 0) * 100)])));
  const sum = Object.values(w).reduce((a, b) => a + b, 0) || 1;
  return (
    <section id="tune" aria-labelledby="tune-title" className="space-y-4">
      <h2 id="tune-title" className="font-display text-2xl font-[800] [font-stretch:115%]">Change what matters</h2>
      <p className="text-sm text-[#8B97A5] max-w-[64ch]">Atlas filters hard limits first (budgets, seats, dates), then ranks what&apos;s left by these weights. Move them and run the whole simulation again.</p>
      <div className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
        {KEYS.map(([k, label]) => (
          <label key={k} className="grid grid-cols-[1fr_3rem] items-center gap-x-3 text-sm">
            <span>{label}</span>
            <span className="text-right tabular-nums text-[#8B97A5]">{Math.round((w[k] / sum) * 100)}%</span>
            <input type="range" min={0} max={100} value={w[k]} onChange={(e) => setW({ ...w, [k]: +e.target.value })}
              className="col-span-2 accent-[#FF5A36]" aria-label={`${label} weight`} />
          </label>
        ))}
      </div>
      <button type="button" disabled={!!disabled || running} onClick={() => onRun(Object.fromEntries(Object.entries(w).map(([k, v]) => [k, v / sum])))}
        className="rounded-full border border-[#FF5A36] px-5 py-2 font-semibold text-[#FF5A36] hover:bg-[#FF5A36] hover:text-[#0D1117] disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-white">
        {running ? "Simulating…" : "Run the simulation again"}
      </button>
      {disabled && <p className="text-sm text-[#8B97A5]">{disabled}</p>}
    </section>
  );
}
