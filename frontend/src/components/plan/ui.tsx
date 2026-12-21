// Small form pieces shared by the plan screens. Labels are always visible and tied to their inputs.
import type { ReactNode } from "react";

export const input =
  "w-full rounded-xl border border-edge bg-panel px-3.5 py-2.5 text-paper placeholder:text-fog/70 focus:border-lake focus:outline-none focus-visible:ring-2 focus-visible:ring-lake/40 disabled:opacity-60";
export const primary =
  "rounded-full bg-signal px-6 py-3 font-bold text-night hover:bg-[#ff7350] disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-paper";
export const secondary =
  "rounded-full border border-edge px-4 py-2 text-sm font-semibold text-paper hover:border-fog disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-paper";
export const link =
  "font-semibold text-lake underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-paper disabled:opacity-50";

export function Field({ id, label, hint, children }: { id: string; label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block font-semibold">{label}</label>
      {children}
      {hint && <p id={`${id}-hint`} className="text-sm text-fog">{hint}</p>}
    </div>
  );
}

export function ErrorLine({ children }: { children: ReactNode }) {
  if (!children) return null;
  return <p role="alert" className="rounded-xl bg-signal/10 px-3.5 py-2.5 text-sm text-paper ring-1 ring-signal/40">{children}</p>;
}

export function Section({ title, children, aside }: { title: string; children: ReactNode; aside?: ReactNode }) {
  const id = `s-${title.toLowerCase().replace(/[^a-z]+/g, "-")}`;
  return (
    <section aria-labelledby={id} className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id={id} className="font-display text-2xl font-[800] tracking-[-0.01em] [font-stretch:112%]">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export const usd = (n: number) => `$${n.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;

/** "Mar 1 to Mar 31" from ISO calendar dates (shown as written: no time zone shift). */
export function dateRange(a: string, b: string) {
  const f = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
  return a === b ? f(a) : `${f(a)} to ${f(b)}`;
}
