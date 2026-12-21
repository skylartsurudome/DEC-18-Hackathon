import type { ExpenseBreakdown, ExpenseItem } from "./types";

export const LABELS = { best_overall: "Best overall", best_value: "Best value", most_memorable: "Most memorable" } as const;

export function money(x: number, cents = false) {
  return `$${x.toLocaleString("en-US", { minimumFractionDigits: cents ? 2 : 0, maximumFractionDigits: cents ? 2 : 0 })}`;
}

// Fixture people are fictional; ids look like usr_maya.
export function firstName(id: string) {
  const s = id.replace(/^usr_/, "").replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** A person's display name: from the plan's own names when given (real groups; someone removed from the plan is
 * "Someone"), else from the sample id. */
export function who(id: string, names?: Record<string, string>) {
  return names ? (names[id] ?? "Someone") : firstName(id);
}

// The sample trip is in California; real plans pass their own time zone.
const TZ = "America/Los_Angeles";
export function day(iso: string, tz = TZ) {
  return new Date(iso).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: tz });
}
export function time(iso: string, tz = TZ) {
  return new Date(iso).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: tz });
}
export function dayKey(iso: string, tz = TZ) {
  return new Date(iso).toLocaleDateString("en-CA", { timeZone: tz });
}

export const REASON_TEXT: Record<string, string> = {
  over_budget: "Over someone's budget",
  departs_before_availability: "Leaves before the dates start",
  returns_after_window: "Gets back after the dates end",
  not_enough_seats: "Not enough seats",
  no_transit_to_area: "No transit there",
  not_enough_ski_days: "No time to ski",
  lodging_capacity: "Lodging too small",
  travel_time_exceeded: "Drive too long",
  arrives_after_midnight: "Arrives after midnight",
  duration_out_of_range: "Wrong trip length",
  required_participant_unavailable: "Someone required is out",
  min_participants: "Too few people",
  accessibility: "Not accessible",
  date_blackout: "Blackout date",
  dietary: "Dietary needs unmet",
};
// Muted, distinct hues for rejection reasons; signal orange is reserved for the winners.
export const REASON_COLORS = ["#8E7CC3", "#C9A227", "#5F9E8F", "#B5656B", "#6B8CC7", "#9A8F7A", "#7FA650", "#A86FA0"];

const PERSONAL = new Set(["food", "tickets", "activities", "rentals"]);
export const isPersonal = (it: ExpenseItem) => PERSONAL.has(it.category) || it.label.includes("per rider");

// Same rule as agents/atlas/src/jump_atlas/commit.py::resplit (used only when the backend is offline).
export function resplit(base: ExpenseBreakdown, going: string[]): ExpenseBreakdown {
  const g = new Set(going);
  const items: ExpenseItem[] = [];
  for (const it of base.items) {
    if (isPersonal(it)) {
      const among = it.split_among.filter((u) => g.has(u));
      if (among.length) items.push({ ...it, split_among: among, total: +(it.per_person * among.length).toFixed(2) });
    } else {
      let among = it.split_among.filter((u) => g.has(u));
      if (!among.length) among = [...going];
      if (among.length) items.push({ ...it, split_among: among, per_person: +(it.total / among.length).toFixed(2) });
    }
  }
  const per_member: Record<string, number> = {};
  for (const u of going) per_member[u] = +items.filter((i) => i.split_among.includes(u)).reduce((a, i) => a + i.per_person, 0).toFixed(2);
  const total = +items.reduce((a, i) => a + i.total, 0).toFixed(2);
  return { items, total, per_person: going.length ? +(total / going.length).toFixed(2) : 0, per_member };
}
