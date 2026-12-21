// Long-form text pages (privacy, terms): a readable measure, clear headings, nothing decorative.
import type { ReactNode } from "react";

export function Prose({ title, updated, children }: { title: string; updated: string; children: ReactNode }) {
  return (
    <main className="mx-auto max-w-2xl px-5 pb-10 pt-10 sm:px-0">
      <h1 className="font-display text-[clamp(2.6rem,8vw,4.2rem)] font-[900] leading-[0.92] tracking-[-0.03em] [font-stretch:122%]">
        {title}
      </h1>
      <p className="mt-3 text-sm text-fog">Last updated {updated}.</p>
      <p className="mt-6 rounded-2xl bg-panel px-4 py-3 text-sm text-paper/80 ring-1 ring-rule">
        This is a working draft. It describes how Jump works today and will be reviewed before Jump launches publicly.
      </p>
      <div className="mt-10 space-y-10 text-[17px] leading-relaxed text-paper/85 [&_h2]:font-display [&_h2]:text-2xl [&_h2]:font-[800] [&_h2]:text-paper [&_h2]:[font-stretch:112%] [&_li]:mt-2 [&_section]:space-y-3 [&_strong]:text-paper [&_ul]:list-disc [&_ul]:pl-5">
        {children}
      </div>
    </main>
  );
}
