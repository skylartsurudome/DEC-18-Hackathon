// Minimal TypeScript views of the Atlas contracts (source of truth: shared/jump_shared/contracts.py).

export type SourceRef = { name: string; kind: string; url?: string | null; is_mock: boolean; retrieved_at?: string | null; creator?: string | null };
export type Provenance = { mode: "live" | "mock" | "mixed"; sources: SourceRef[]; notes: string[]; generated_at: string };
export type ExpenseItem = { category: string; label: string; total: number; split_among: string[]; per_person: number; source?: string | null };
export type ExpenseBreakdown = { items: ExpenseItem[]; total: number; per_person: number; per_member: Record<string, number> };
export type ActivitySlot = { activity_id: string; name: string; category: string; start: string; end: string; participants: string[]; weather_sensitive: boolean; cost_per_person: number };
export type Candidate = {
  candidate_id: string; start: string; end: string; participants: string[];
  destination: { name: string; region?: string | null };
  transport: { mode: string; vehicles: string[]; depart_at: string; return_at: string; travel_minutes_each_way: number; notes: string[] };
  accommodation?: { listing_id: string; name: string; location: { name: string }; nights: number; capacity: number; price_per_night: number; features: string[]; image_url?: string | null } | null;
  activities: ActivitySlot[];
  meals: { meal_id: string; label: string; at: string; style: string; cost_per_person: number }[];
  expenses: ExpenseBreakdown;
  features: Record<string, number>;
};
export type Weather = { day: string; summary: string; high_f?: number | null; low_f?: number | null; snow_in?: number | null; source: string };
export type Ranked = {
  label: "best_overall" | "best_value" | "most_memorable"; rank: number; candidate: Candidate;
  score: { total: number; components: Record<string, number>; cost_per_person: number; satisfaction: number };
  headline: string; why_selected: string; computed_comparisons: string[]; tradeoffs: string[]; risks: string[];
  backup_plans: string[]; reservation_requirements: string[]; weather: Weather[]; sources: SourceRef[];
};
export type Simulation = {
  generated: number; rejected: number; feasible: number; shortlisted: number; rejection_reasons: Record<string, number>;
  weights: Record<string, number>; duration_ms: number; random_seed?: number | null; provenance: Provenance;
};
export type AtlasPlan = { experience_id: string; recommendations: Ranked[]; simulation: Simulation; provenance: Provenance; revision_request?: { reason: string } | null };
export type RSVPStatus = "in" | "maybe" | "out" | "pending";
export type RSVP = { event_id: string; user_id: string; status: RSVPStatus; responded_at?: string | null };
export type EventProposal = {
  event_id: string; experience_id: string; group_id: string; title: string; location: { name: string };
  start: string; end: string; selected: Ranked; alternatives: Ranked[]; price_per_person_estimate: number;
  rsvps: RSVP[]; committed_count: number; min_participants: number; status: string;
};
// [x = highest individual share $, y = mean satisfaction, feasible 0/1, reason index (-1 none), weighted total]
export type Point = [number, number, number, number, number];
export type CompactRun = {
  plan: AtlasPlan; points: Point[]; reasons: string[]; picks: Partial<Record<Ranked["label"], number>>;
  proposal?: EventProposal; recorded?: boolean;
};
