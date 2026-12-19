// Shapes returned by the Ordinal agent (SchedulingResult + OrdinalInsights). Public fields only.

export type Conflict = { user_id: string; public_reason: string };

export type Window = {
  window_id: string;
  start: string;
  end: string;
  rank: number;
  participants_available: string[];
  participants_unavailable: Conflict[];
  feasibility_score: number;
  confidence: number;
  protected_time_respected: string[];
  travel_buffer_minutes: number;
  explanation: string;
};

export type Step = {
  round: number;
  actor: string;
  action: "propose" | "reject" | "counter" | "accept" | "info";
  window_id?: string | null;
  public_reason: string;
};

export type SchedulingResult = {
  experience_id: string;
  windows: Window[];
  suggested_modifications: string[];
  negotiation_log: Step[];
  hidden_workload_hours: Record<string, number>;
  confidence: number;
  provenance: { mode: "live" | "mock" | "mixed"; generated_by: string; notes: string[] };
};

export type Segment = { start: string; end: string; status: string; label: string };

export type WorkloadEstimate = {
  workload_id: string;
  label: string;
  hours: number;
  base_hours: number;
  buffer: number;
  confirmed: boolean;
  status: "estimated" | "confirmed";
  due_at: string;
  unplaced_hours: number;
};

export type DayReport = {
  date: string;
  frame: [string, string];
  looked_free_hours: number;
  genuinely_free_hours: number;
  breakdown: { label: string; hours: number }[];
  reserved_today_hours: number;
};

export type Person = {
  user_id: string;
  has_data: boolean;
  hidden_workload_hours: number;
  timeline: Segment[];
  workloads: WorkloadEstimate[];
  days: DayReport[];
};

export type Insights = {
  first: string;
  last: string;
  timezone: string;
  people: Person[];
  reveal: (DayReport & { user_id: string }) | null;
  agents: Record<string, string>;
  provenance_mode: string;
};

export const TZ = "America/Los_Angeles";

export function displayName(uid: string): string {
  const base = uid.startsWith("usr_") ? uid.slice(4) : uid;
  return base.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function fmtWhen(iso: string): string {
  return new Date(iso).toLocaleString("en-US", {
    timeZone: TZ, weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
}

export function shortAddr(a: string): string {
  return a.startsWith("agent1") ? `${a.slice(0, 10)}…${a.slice(-4)}` : a;
}

export const PERSON_COLORS: Record<string, string> = {
  usr_maya: "#FF5A36",
  usr_theo: "#F5B700",
  usr_priya: "#4ADE80",
  usr_jordan: "#60A5FA",
  usr_sam: "#C084FC",
  usr_leo: "#F472B6",
};
