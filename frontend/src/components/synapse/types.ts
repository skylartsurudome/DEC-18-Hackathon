// Shapes returned by the Synapse agent for contract "SynapseAnalyze" (see agents/synapse/src/jump_synapse/brief.py).

export type Evidence = {
  source_type: string;
  source_id: string;
  quote?: string | null;
  timestamp?: string | null;
  weight: number;
};

export type SignalChip = {
  key: string;
  label: string;
  value: number;
  kind: "preference" | "budget" | "blocker" | "logistics" | "stance";
  corrected: boolean;
  evidence: Evidence[];
};

export type MemberAnalysis = {
  user_id: string;
  display_name: string;
  stance: string;
  conditions: string[];
  messages: number;
  satisfaction: number;
  chips: SignalChip[];
};

export type MessageInsight = {
  message_id: string;
  sender_id: string;
  sent_at?: string | null;
  text: string;
  reactions: string[];
  inspiration?: string | null;
  intent: "joke" | "casual" | "tentative" | "strong" | "committed";
  options: Record<string, number>;
  destinations: string[];
  is_trigger: boolean;
};

export type BundleOption = {
  label: string;
  core: string[];
  optional: string[];
  score: number;
  mean_satisfaction: number;
  min_satisfaction: number;
};

export type ScoredOption = {
  option_id: string;
  label: string;
  score: number;
  supporters: string[];
  detractors: string[];
  why?: string | null;
};

export type Brief = {
  experience_id: string;
  title: string;
  participants: string[];
  activity_categories: ScoredOption[];
  destination_candidates: { name: string; region?: string | null; score: number; why: string }[];
  budget: { per_person_soft_max?: number | null; per_person_hard_max?: number | null; per_member_hard_max: Record<string, number> };
  consensus: {
    inclusion: { user_id: string; satisfaction: number; how_included: string }[];
    mean_satisfaction: number;
    min_satisfaction: number;
    explanation: string;
    priorities: Record<string, number>;
    confidence: number;
  };
  scheduling_request?: { constraints: { user_id?: string | null; kind: string; public_reason: string; start?: string | null }[] } | null;
  unresolved_questions: string[];
  forgotten_plans: string[];
  confidence: number;
  intent: { intent_strength: string; is_actionable: boolean; raw_text: string };
  provenance: { mode: "live" | "mock" | "mixed"; notes: string[]; generated_by: string };
};

export type SynapseAnalysis = {
  experience_id: string;
  brief: Brief;
  members: MemberAnalysis[];
  messages: MessageInsight[];
  alternatives: BundleOption[];
  plan_history: string[];
  nash_welfare: number;
  evaluated_bundles: number;
  filtered_bundles: number;
  provenance: Brief["provenance"];
};

export type Priorities = { majority: number; fairness: number; enthusiasm: number };
export type Correction = { user_id: string; value: string; sentiment: number };

export const OPTION_LABELS: Record<string, string> = {
  skiing: "skiing / snowboarding",
  cozy_cabin: "cozy cabin",
  hot_tub: "hot tub",
  photography: "scenic photo spots",
  sledding: "sledding",
  snowshoeing: "snowshoeing",
  board_games: "board games",
  cook_together: "cooking together",
  food: "eating out",
  low_cost: "keeping it cheap",
  early_start: "early starts",
};

export const label = (k: string) => OPTION_LABELS[k] ?? k.replace(/_/g, " ");
