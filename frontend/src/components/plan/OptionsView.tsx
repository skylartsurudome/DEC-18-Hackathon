"use client";

// The options: the real simulation replayed, then up to three picks. The organizer sends one to the group.
import { useState } from "react";
import OptionPanel from "@/components/atlas/OptionPanel";
import SimulationReplay from "@/components/atlas/SimulationReplay";
import type { CompactRun, Ranked } from "@/components/atlas/types";
import type { Options } from "@/lib/plan-client";
import { primary } from "./ui";

type Props = {
  options: Options; names: Record<string, string>; tz?: string; isOrganizer: boolean; finding: boolean;
  onChoose: (label: Ranked["label"]) => Promise<void>; onFindAgain: () => void;
};

const WHY: Record<Ranked["label"], string> = {
  best_overall: "The best balance of what everyone's into, what it costs, how fair it is to each person, and how easy the trip is.",
  best_value: "Costs less than Best overall while keeping the group nearly as happy.",
  most_memorable: "More memorable than Best overall (the place and what you'd do there), and still within everyone's budget.",
};

const list = (xs: string[]) => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`);

export default function OptionsView({ options, names, tz, isOrganizer, finding, onChoose, onFindAgain }: Props) {
  const recs = options.recommendations;
  const [selected, setSelected] = useState<Ranked["label"]>(recs[0]?.label ?? "best_overall");
  const [sending, setSending] = useState(false);
  const run: CompactRun = {
    plan: {
      experience_id: "", recommendations: recs, revision_request: null,
      simulation: { ...options.simulation, provenance: { mode: "live", sources: [], notes: [], generated_at: "" } },
      provenance: { mode: "live", sources: [], notes: [], generated_at: "" },
    },
    points: options.points, reasons: options.reasons, picks: options.picks,
  };
  const leftOut = options.left_out[selected] ?? [];

  return (
    <section aria-label="Your options" className="space-y-10">
      {options.out_of_date && (
        <div className="space-y-3 rounded-2xl bg-maybe/10 p-4 ring-1 ring-maybe/50">
          <p>{list(options.changed_since)} answered since these options were found, so they aren&apos;t in these numbers.</p>
          {isOrganizer && <button type="button" onClick={onFindAgain} disabled={finding} className={primary}>
            {finding ? "Working through every combination…" : "Find options again"}</button>}
        </div>
      )}

      {options.points.length > 0 && (
        <SimulationReplay key={options.computed_at ?? "run"} run={run} selected={selected} onSelect={setSelected}
          heading="h2" hiddenPoints={options.hidden_points} />
      )}

      {options.unanswered.length > 0 && (
        <p className="text-fog">Not in these numbers yet: {list(options.unanswered)} {options.unanswered.length === 1 ? "hasn't" : "haven't"} answered.</p>
      )}

      {recs.length > 0 ? (
        <div className="space-y-4">
          {leftOut.length > 0 && <p>{list(leftOut)} can&apos;t make these dates.</p>}
          <OptionPanel recs={recs} selected={selected} onSelect={setSelected} names={names} tz={tz} canPropose={isOrganizer}
            whyTitle="Why this option" whyText={WHY} proposing={sending}
            onPropose={async (label) => { setSending(true); try { await onChoose(label); } finally { setSending(false); } }} />
        </div>
      ) : (
        <div className="space-y-2 rounded-2xl bg-panel p-5 ring-1 ring-rule">
          <h2 className="text-xl font-bold">No trip fits yet</h2>
          <p className="max-w-[62ch]">{options.blocker}</p>
          {isOrganizer && <p className="text-sm text-fog">Change the places or dates below, then find options again.</p>}
        </div>
      )}

      {options.notes.length > 0 && (
        <ul className="space-y-1 text-sm text-fog">{options.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      )}
    </section>
  );
}
