// Types mirroring Nostalgia's output (ExperienceRecap + NostalgiaRecap extras). Source of truth:
// shared/jump_shared/contracts.py and agents/nostalgia/src/jump_nostalgia/models.py.

export type Palette = { background: string; foreground: string; accent: string; secondary?: string | null };
export type RecapStat = { label: string; value: string; unit?: string | null; derived_from: string };
export type Evidence = { source_type: string; source_id: string; quote?: string | null; timestamp?: string | null };
export type RecapAward = {
  award_id: string;
  title: string;
  recipient_id: string;
  reason: string;
  evidence: Evidence[];
  removable: boolean;
};
export type ApprovedQuote = { quote_id: string; speaker_id: string; text: string; said_at?: string | null; context?: string | null };
export type RealityRow = {
  status: "happened" | "changed" | "skipped" | "bonus" | string;
  planned?: string | null;
  planned_time?: string | null;
  actual?: string | null;
  actual_time?: string | null;
  note?: string | null;
};

/** Decorative AI-generated art (Runware): stylized, no people, always labeled. */
export type RecapArt = {
  asset_id: string;
  uri: string;
  provider: string;
  model?: string | null;
  prompt?: string | null;
  ai_generated: boolean;
  label: string;
};

export type SlideKind =
  | "opening" | "how_it_started" | "made_it_out" | "numbers" | "funniest_moment" | "quote" | "awards"
  | "expectations_vs_reality" | "highlight_reel" | "friendship" | "next_adventure" | "custom";

export type RecapSlide = {
  slide_id: string;
  order: number;
  kind: SlideKind;
  title: string;
  subtitle?: string | null;
  body?: string | null;
  media_ids: string[];
  quote?: ApprovedQuote | null;
  stats: RecapStat[];
  awards: RecapAward[];
  palette?: Palette | null;
  layout: string;
  duration_ms: number;
  evidence: Evidence[];
  approved: boolean;
  removable: boolean;
  kicker?: string | null;
  caption?: string | null;
  rows?: RealityRow[];
  pinned?: boolean;
  background_art?: RecapArt | null;
};

export type RecapMedia = {
  media_id: string;
  kind: "photo" | "video" | "voice_note" | "screenshot" | string;
  uri: string;
  caption?: string | null;
  contributed_by?: string | null;
  tagged_user_ids: string[];
  captured_at?: string | null;
  duration_s?: number | null;
  is_demo_placeholder: boolean;
  is_favorite: boolean;
  moment_score?: number | null;
  vision_caption?: string | null;
  colors: string[];
};

export type RecapPerson = { user_id: string; name: string; color: string };

export type Recap = {
  recap_id: string;
  experience_id: string;
  group_id?: string | null;
  title: string;
  slides: RecapSlide[];
  visibility: "private" | "group" | "link";
  generated_at: string;
  provenance: { mode: "live" | "mock" | "mixed"; generated_by: string; notes: string[] };
  media?: RecapMedia[];
  people?: RecapPerson[];
  viewer_user_id?: string | null;
  is_sample?: boolean;
  award_badges?: Record<string, RecapArt>;
  report?: {
    approved_media: number;
    near_duplicate_clusters: string[][];
    cluster_method?: string | null;
    running_jokes: string[];
    funniest_ranking: string[];
    candidate_slides: string[];
    features: string[];
  };
};

export type Approvals = {
  approved_slide_ids: string[];
  removed_slide_ids: string[];
  slide_order: string[];
  pinned_media_ids: string[];
  removed_media_ids: string[];
  rejected_caption_slide_ids: string[];
  removed_award_ids: string[];
};

export const emptyApprovals = (): Approvals => ({
  approved_slide_ids: [],
  removed_slide_ids: [],
  slide_order: [],
  pinned_media_ids: [],
  removed_media_ids: [],
  rejected_caption_slide_ids: [],
  removed_award_ids: [],
});
