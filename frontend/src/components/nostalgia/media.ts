import type { Approvals, Recap, RecapArt, RecapMedia, RecapSlide } from "./types";

/** Map a media URI from the recap to something the browser can load. */
export function mediaUrl(uri: string): string | null {
  if (/^(https?:|data:|blob:)/.test(uri)) return uri;
  if (uri.startsWith("/fixtures/")) return uri; // frontend/public/fixtures -> shared/fixtures
  const m = uri.match(/^(?:\.\/)?agents\/nostalgia\/fixtures\/(.+)$/);
  if (m) return `/nostalgia/assets/${m[1]}`;
  return null; // local paths outside the app are never exposed to the browser
}

export function isVideoFile(uri: string): boolean {
  return /\.(mp4|webm|mov|m4v)(\?|$)/i.test(uri);
}

/** Fixture placeholders are SVG cards with baked-in labels; the UI draws clean art instead. */
export function isPlaceholderMedia(m?: RecapMedia | null): boolean {
  return !!m?.is_demo_placeholder && /\.svg(\?|$)/i.test(m.uri);
}

/** Only generated art the app itself serves (frontend/public/generated). */
export function artUrl(art?: RecapArt | null): string | null {
  return art && /^\/generated\/[\w/-]+\.(webp|png|jpe?g)$/.test(art.uri) ? art.uri : null;
}

// Slides whose hero is a contributed photo: AI art only fills in when there is no real photo (never replaces one).
export const PHOTO_SLIDES = new Set(["opening", "how_it_started", "made_it_out", "friendship"]);

/** The background art this slide actually shows (null when a real photo takes the space). */
export function shownArt(recap: Recap, slide: RecapSlide): RecapArt | null {
  const art = artUrl(slide.background_art) ? slide.background_art! : null;
  if (!art || !PHOTO_SLIDES.has(slide.kind)) return art;
  const m = mediaById(recap)[slide.media_ids[0]];
  return !m || isPlaceholderMedia(m) ? art : null;
}

export function badgeFor(recap: Recap, awardId: string): RecapArt | null {
  const b = recap.award_badges?.[awardId];
  return artUrl(b) ? b! : null;
}

/** True when anything on this slide is AI-generated, so the player shows the label. */
export function slideUsesAiArt(recap: Recap, slide: RecapSlide): boolean {
  return !!shownArt(recap, slide) || (slide.kind === "awards" && slide.awards.some((a) => badgeFor(recap, a.award_id)));
}

export function mediaById(recap: Recap): Record<string, RecapMedia> {
  return Object.fromEntries((recap.media ?? []).map((m) => [m.media_id, m]));
}

export function nameOf(recap: Recap, userId?: string | null): string {
  if (!userId) return "";
  return recap.people?.find((p) => p.user_id === userId)?.name ?? userId;
}

export function colorOf(recap: Recap, userId?: string | null): string {
  return recap.people?.find((p) => p.user_id === userId)?.color ?? "#FF5A36";
}

const NEUTRAL_TITLES: Partial<Record<string, string>> = {
  funniest_moment: "Funniest moment",
  friendship: "The friendship",
  how_it_started: "How it started",
  quote: "Quote of the trip",
  made_it_out: "You made it out of the group chat.",
};

/** Client-side twin of agents/nostalgia approvals.apply (used for instant edits and offline mode). */
export function applyApprovals(recap: Recap, ap: Approvals): RecapSlide[] {
  const removed = new Set(ap.removed_slide_ids);
  const approved = new Set(ap.approved_slide_ids);
  const rejected = new Set(ap.rejected_caption_slide_ids);
  const removedAwards = new Set(ap.removed_award_ids);
  let slides = recap.slides
    .filter((s) => !(removed.has(s.slide_id) && s.kind !== "opening" && s.kind !== "next_adventure"))
    .map((s) => {
      const out: RecapSlide = { ...s, approved: approved.has(s.slide_id) || s.approved };
      if (rejected.has(s.slide_id)) {
        out.caption = null;
        out.body = null;
        if (NEUTRAL_TITLES[s.kind]) out.title = NEUTRAL_TITLES[s.kind]!;
      }
      out.awards = s.awards.filter((a) => !removedAwards.has(a.award_id));
      return out;
    })
    .filter((s) => s.kind !== "awards" || s.awards.length > 0);
  if (ap.slide_order.length) {
    const pos = new Map(ap.slide_order.map((id, i) => [id, i]));
    const first = slides.filter((s) => s.kind === "opening");
    const last = slides.filter((s) => s.kind === "next_adventure");
    const mid = slides
      .filter((s) => s.kind !== "opening" && s.kind !== "next_adventure")
      .sort((a, b) => (pos.get(a.slide_id) ?? 1000 + a.order) - (pos.get(b.slide_id) ?? 1000 + b.order));
    slides = [...first, ...mid, ...last];
  }
  return slides.map((s, i) => ({ ...s, order: i }));
}

export function splitSentences(text: string): string[] {
  const parts = text.match(/[^.!?]+[.!?]+["”]?|[^.!?]+$/g);
  return (parts ?? [text]).map((p) => p.trim()).filter(Boolean);
}
