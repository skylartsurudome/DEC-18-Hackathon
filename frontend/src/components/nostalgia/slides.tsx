"use client";

import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { ArrowRight, Camera, ChefHat, Clock, Compass, Flame, Music, Sparkles, Sunrise, Trophy } from "lucide-react";

import { PHOTO_SLIDES, artUrl, badgeFor, colorOf, isPlaceholderMedia, isVideoFile, mediaById, mediaUrl, nameOf, shownArt, splitSentences } from "./media";
import type { Recap, RecapArt, RecapAward, RecapMedia, RecapSlide } from "./types";

type SlideProps = { slide: RecapSlide; recap: Recap; paused: boolean };

const ease = [0.22, 1, 0.36, 1] as const;

// ---------------------------------------------------------------------------
// Shared pieces
// ---------------------------------------------------------------------------

export function SampleBadge({ label = "Sample media" }: { label?: string }) {
  return (
    <span className="rounded-full bg-black/70 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.18em] text-white ring-1 ring-white/20 backdrop-blur">
      {label}
    </span>
  );
}

/** Label for anything AI-generated on screen (Runware art). Never omitted when art is shown. */
export function AiArtBadge() {
  return (
    <span
      className="rounded-full bg-black/70 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.18em] text-white ring-1 ring-white/20 backdrop-blur"
      title="Stylized background and badge art generated with Runware. Decoration only: no people, never a real photo."
    >
      AI art · Runware
    </span>
  );
}

function ArtImage({ art, kenBurns = false, className = "" }: { art: RecapArt; kenBurns?: boolean; className?: string }) {
  return (
    <motion.img
      src={artUrl(art) ?? undefined}
      alt=""
      aria-hidden
      className={`absolute inset-0 h-full w-full object-cover ${className}`}
      initial={kenBurns ? { scale: 1.1 } : false}
      animate={kenBurns ? { scale: 1 } : undefined}
      transition={{ duration: 8, ease: "easeOut" }}
      draggable={false}
    />
  );
}

function Placeholder({ media, quiet = false }: { media?: RecapMedia; quiet?: boolean }) {
  // Sample placeholder art: the item's own colors, an abstract shape, and its caption as a small label.
  const [a, b] = media?.colors?.length ? [media.colors[0], media.colors[1] ?? "#0B0B10"] : ["#FF5A36", "#14123A"];
  return (
    <div className="absolute inset-0 overflow-hidden" style={{ background: `linear-gradient(150deg, ${a}, ${b})` }}>
      <div className="absolute -right-1/4 top-[12%] h-[70%] w-[90%] rounded-full opacity-40 blur-2xl" style={{ background: b }} />
      <div className="absolute -left-1/4 bottom-[18%] h-[45%] w-[70%] rounded-full opacity-30 blur-2xl" style={{ background: a }} />
      {!quiet && media?.caption && (
        <p className="absolute left-4 top-16 max-w-[70%] rounded-full bg-black/35 px-3 py-1 text-[11px] font-semibold text-white/90 backdrop-blur">
          {media.kind === "video" ? "▶ " : ""}
          {media.caption}
        </p>
      )}
    </div>
  );
}

export function MediaFill({
  media,
  className = "",
  kenBurns = false,
  paused = false,
  quiet = false,
  art,
}: {
  media?: RecapMedia;
  className?: string;
  kenBurns?: boolean;
  paused?: boolean;
  quiet?: boolean;
  art?: RecapArt | null;
}) {
  const url = media ? mediaUrl(media.uri) : null;
  const [broken, setBroken] = useState(false);
  // Fixture placeholders are SVG cards with baked-in labels: show the slide's AI art if it has some (labeled by the
  // player), else clean gradient sample art. A real contributed photo always wins over AI art.
  if (!media || !url || broken || isPlaceholderMedia(media)) {
    return art && artUrl(art) && !broken ? <ArtImage art={art} kenBurns={kenBurns} /> : <Placeholder media={media} quiet={quiet} />;
  }
  if (isVideoFile(media.uri)) {
    return (
      <video
        className={`absolute inset-0 h-full w-full object-cover ${className}`}
        src={url}
        autoPlay={!paused}
        muted
        playsInline
        loop
        onError={() => setBroken(true)}
      />
    );
  }
  return (
    <motion.img
      src={url}
      alt={media.caption ?? ""}
      onError={() => setBroken(true)}
      className={`absolute inset-0 h-full w-full object-cover ${className}`}
      initial={kenBurns ? { scale: 1.12 } : false}
      animate={kenBurns ? { scale: 1 } : undefined}
      transition={{ duration: 7, ease: "easeOut" }}
      draggable={false}
    />
  );
}

function Kicker({ children, color }: { children: React.ReactNode; color: string }) {
  return (
    <motion.p
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease }}
      className="text-[11px] font-black uppercase tracking-[0.32em]"
      style={{ color }}
    >
      {children}
    </motion.p>
  );
}

function CountUp({ value, delay = 0 }: { value: string; delay?: number }) {
  // Animate the leading number of a value like "153", "$2,014" or "4 of 6"; everything else is kept verbatim.
  const m = value.match(/^(\D*)([\d,]+(?:\.\d+)?)(.*)$/);
  const target = m ? parseFloat(m[2].replace(/,/g, "")) : NaN;
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!m || Number.isNaN(target)) return;
    let raf = 0;
    const start = performance.now() + delay * 1000;
    const dur = 1100;
    const tick = (t: number) => {
      const p = Math.min(1, Math.max(0, (t - start) / dur));
      setN(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, delay]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!m || Number.isNaN(target)) return <>{value}</>;
  const shown = m[2].includes(",") ? Math.round(n).toLocaleString("en-US") : String(Math.round(n));
  return (
    <>
      {m[1]}
      {shown}
      {m[3]}
    </>
  );
}

function Bubble({ text, who, color, small = false }: { text: string; who: string; color: string; small?: boolean }) {
  return (
    <div className={`max-w-[85%] ${small ? "text-sm" : "text-xl"}`}>
      <p className="mb-1 text-[11px] font-bold uppercase tracking-widest" style={{ color }}>
        {who}
      </p>
      <div className="rounded-[22px] rounded-bl-md bg-white px-4 py-3 font-semibold leading-snug text-neutral-900 shadow-xl">
        {text}
      </div>
    </div>
  );
}

const stripQuotes = (s: string) => s.replace(/^[“"]|[”"]$/g, "");

// ---------------------------------------------------------------------------
// Compositions (one idea per slide)
// ---------------------------------------------------------------------------

function Opening({ slide, recap }: SlideProps) {
  const media = mediaById(recap)[slide.media_ids[0]];
  const p = slide.palette!;
  return (
    <div className="absolute inset-0">
      <MediaFill media={media} kenBurns art={slide.background_art} />
      <div className="absolute inset-0" style={{ background: `linear-gradient(180deg, transparent 25%, ${p.background}EE 78%)` }} />
      <div className="absolute inset-x-0 bottom-0 space-y-4 p-7 pb-12">
        <Kicker color={p.accent}>{slide.kicker}</Kicker>
        <motion.h1
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.9, delay: 0.15, ease }}
          className="nst-display text-[44px] font-black leading-[0.92] tracking-tight"
        >
          {slide.title}
        </motion.h1>
        <motion.p initial={{ opacity: 0 }} animate={{ opacity: 0.85 }} transition={{ delay: 0.7 }} className="text-sm">
          {slide.subtitle}
        </motion.p>
      </div>
    </div>
  );
}

function HowItStarted({ slide, recap }: SlideProps) {
  const media = mediaById(recap)[slide.media_ids[0]];
  const p = slide.palette!;
  const ev = slide.evidence.find((e) => e.source_type === "chat_message");
  const who = slide.subtitle ?? "";
  return (
    <div className="absolute inset-0">
      <motion.div
        className="absolute inset-0"
        initial={{ clipPath: "circle(0% at 50% 46%)" }}
        animate={{ clipPath: "circle(120% at 50% 46%)" }}
        transition={{ delay: 2.1, duration: 1.4, ease }}
      >
        <MediaFill media={media} kenBurns art={slide.background_art} />
        <div className="absolute inset-0 bg-black/30" />
      </motion.div>
      <div className="absolute inset-x-0 top-0 p-7 pt-14">
        <Kicker color={p.accent}>{slide.kicker}</Kicker>
      </div>
      <motion.div
        className="absolute inset-x-0 top-[34%] flex justify-start px-7"
        initial={{ opacity: 0, scale: 0.6, y: 20 }}
        animate={{ opacity: 1, scale: [0.6, 1.04, 1], y: 0 }}
        transition={{ duration: 0.7, ease }}
      >
        <motion.div animate={{ y: [0, 0, -150], scale: [1, 1, 0.82] }} transition={{ delay: 2.1, duration: 1.2, times: [0, 0.01, 1], ease }}>
          <Bubble text={stripQuotes(ev?.quote ?? slide.title)} who={who} color={p.accent} />
        </motion.div>
      </motion.div>
      <motion.p
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 3.0, duration: 0.6 }}
        className="nst-display absolute inset-x-0 bottom-0 p-7 pb-14 text-3xl font-black leading-tight drop-shadow-lg"
      >
        {slide.caption}
      </motion.p>
    </div>
  );
}

function MadeItOut({ slide, recap }: SlideProps) {
  const media = mediaById(recap)[slide.media_ids[0]];
  const p = slide.palette!;
  const lead = slide.stats[0];
  return (
    <div className="absolute inset-0 flex flex-col">
      <div className="relative flex-1 overflow-hidden">
        <MediaFill media={media} kenBurns art={slide.background_art} />
        <div className="absolute inset-0" style={{ background: `linear-gradient(180deg, ${p.background}00 40%, ${p.background})` }} />
        {slide.body && (
          <motion.div
            className="absolute left-5 top-14"
            initial={{ opacity: 0, x: -20, rotate: -4 }}
            animate={{ opacity: 1, x: 0, rotate: -3 }}
            transition={{ delay: 0.3, duration: 0.6, ease }}
          >
            <Bubble text={stripQuotes(slide.body)} who="the group chat" color={p.accent} small />
          </motion.div>
        )}
      </div>
      <div className="space-y-2 p-7 pb-12">
        <Kicker color={p.accent}>{slide.kicker}</Kicker>
        {lead && (
          <p className="nst-display text-[96px] font-black leading-none" style={{ color: p.accent }}>
            <CountUp value={lead.value} delay={0.4} />
          </p>
        )}
        <p className="text-base font-semibold opacity-90">{slide.subtitle}</p>
        <motion.h2
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 1.6, duration: 0.6, ease }}
          className="nst-display text-[30px] font-black leading-[0.95]"
        >
          {slide.title}
        </motion.h2>
      </div>
    </div>
  );
}

function Numbers({ slide }: SlideProps) {
  const p = slide.palette!;
  return (
    <div className="absolute inset-0 flex flex-col justify-center gap-6 p-7">
      <Kicker color={p.foreground}>{slide.kicker}</Kicker>
      <h2 className="nst-display text-4xl font-black leading-none">{slide.title}</h2>
      <div className="grid grid-cols-2 gap-x-5 gap-y-6">
        {slide.stats.map((s, i) => (
          <motion.div
            key={s.label}
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.25 + i * 0.28, duration: 0.6, ease }}
            title={`How we know: ${s.derived_from}`}
          >
            <p className="nst-display text-[44px] font-black leading-none tracking-tight" style={{ color: p.accent === "#FFFFFF" ? p.foreground : p.accent }}>
              <CountUp value={s.value} delay={0.25 + i * 0.28} />
            </p>
            <p className="mt-1 text-[13px] font-semibold leading-tight opacity-90">{s.label}</p>
          </motion.div>
        ))}
      </div>
      <p className="text-[10px] uppercase tracking-widest opacity-60">Every number computed from what the group shared</p>
    </div>
  );
}

function Funniest({ slide, recap }: SlideProps) {
  const media = mediaById(recap)[slide.media_ids[0]];
  const p = slide.palette!;
  const lines = splitSentences(slide.title);
  return (
    <div className="absolute inset-0 flex flex-col p-7 pt-14">
      <Kicker color={p.accent}>{slide.kicker}</Kicker>
      {media && (
        <motion.div
          className="relative mx-auto mt-5 aspect-[4/5] w-[62%] overflow-hidden rounded-md bg-white p-2 pb-9 shadow-2xl"
          initial={{ opacity: 0, rotate: -12, y: 40 }}
          animate={{ opacity: 1, rotate: -4, y: 0 }}
          transition={{ duration: 0.8, ease }}
        >
          <div className="relative h-full w-full overflow-hidden">
            <MediaFill media={media} quiet />
          </div>
          <p className="absolute inset-x-0 bottom-2 truncate px-3 text-center nst-quote text-sm italic text-neutral-800">{slide.caption}</p>
        </motion.div>
      )}
      <div className="mt-auto space-y-1 pb-6">
        {lines.map((l, i) => (
          <motion.p
            key={i}
            initial={{ opacity: 0, x: -16 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.7 + i * 0.75, duration: 0.5, ease }}
            className="nst-display text-[30px] font-black leading-[1.0]"
            style={{ color: i === lines.length - 1 && lines.length > 1 ? p.accent : p.foreground }}
          >
            {l}
          </motion.p>
        ))}
        {slide.body && <p className="pt-3 text-sm opacity-80">{slide.body}</p>}
        <p className="text-xs font-semibold opacity-70">{slide.subtitle}</p>
      </div>
    </div>
  );
}

function Quote({ slide, recap }: SlideProps) {
  const p = slide.palette!;
  const q = slide.quote;
  return (
    <div className="absolute inset-0 flex flex-col justify-center p-7">
      <Kicker color={p.accent}>{slide.kicker}</Kicker>
      <motion.span
        initial={{ opacity: 0, scale: 0.6 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.6, ease }}
        className="nst-quote -mb-10 text-[160px] leading-none"
        style={{ color: p.accent }}
      >
        “
      </motion.span>
      <motion.blockquote
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.25, duration: 0.8, ease }}
        className="nst-quote text-[46px] italic leading-[1.02]"
      >
        {q?.text ?? slide.title}
      </motion.blockquote>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.1 }} className="mt-6 flex items-center gap-3">
        <span className="h-3 w-3 rounded-full" style={{ background: colorOf(recap, q?.speaker_id) }} />
        <p className="text-sm font-bold">{slide.subtitle}</p>
      </motion.div>
      {slide.caption && <p className="mt-2 text-sm opacity-70">{slide.caption}</p>}
    </div>
  );
}

const AWARD_ICONS: Record<string, typeof Trophy> = {
  award_photographer: Camera,
  award_chef: ChefHat,
  award_alarm: Sunrise,
  award_optimist: Clock,
  award_navigator: Compass,
  award_dj: Music,
  award_mvp: Flame,
  award_plan_b: Sparkles,
};

function AwardCard({ award, recap, index, accent }: { award: RecapAward; recap: Recap; index: number; accent: string }) {
  const Icon = AWARD_ICONS[award.award_id] ?? Trophy;
  const badge = badgeFor(recap, award.award_id);
  const color = colorOf(recap, award.recipient_id);
  return (
    <div className="[perspective:900px]">
      <motion.div
        className="relative h-[76px] [transform-style:preserve-3d]"
        initial={{ rotateY: 0, opacity: 0, y: 16 }}
        animate={{ rotateY: 180, opacity: 1, y: 0 }}
        transition={{ opacity: { delay: index * 0.12 }, y: { delay: index * 0.12 }, rotateY: { delay: 0.8 + index * 0.55, duration: 0.7, ease } }}
      >
        <div className="absolute inset-0 flex items-center gap-3 rounded-2xl bg-white/10 px-4 ring-1 ring-white/15 [backface-visibility:hidden]">
          {badge ? (
            // eslint-disable-next-line @next/next/no-img-element -- local generated asset, sized by CSS
            <img src={artUrl(badge)!} alt="" aria-hidden className="h-12 w-12 shrink-0 rounded-full object-cover ring-2 ring-white/20" />
          ) : (
            <Icon className="h-6 w-6 shrink-0" style={{ color: accent }} />
          )}
          <p className="nst-display text-lg font-black leading-tight">{award.title}</p>
        </div>
        <div
          className={`absolute inset-0 flex flex-col justify-center rounded-2xl px-4 [backface-visibility:hidden] [transform:rotateY(180deg)] ${badge ? "pr-16" : ""}`}
          style={{ background: color, color: "#0B0B10" }}
        >
          {badge && (
            // eslint-disable-next-line @next/next/no-img-element -- local generated asset, sized by CSS
            <img src={artUrl(badge)!} alt="" aria-hidden className="absolute right-3 top-1/2 h-11 w-11 -translate-y-1/2 rounded-full object-cover ring-2 ring-black/15" />
          )}
          <p className="text-[10px] font-black uppercase tracking-widest opacity-70">{award.title}</p>
          <p className="nst-display text-xl font-black leading-none">{nameOf(recap, award.recipient_id)}</p>
          <p className="mt-1 line-clamp-2 text-[11px] font-medium leading-tight">{award.reason}</p>
        </div>
      </motion.div>
    </div>
  );
}

function Awards({ slide, recap }: SlideProps) {
  const p = slide.palette!;
  return (
    <div className="absolute inset-0 flex flex-col p-6 pt-14">
      <Kicker color={p.accent}>{slide.kicker}</Kicker>
      <h2 className="nst-display mt-2 text-4xl font-black leading-none">{slide.title}</h2>
      <p className="mt-1 text-xs opacity-75">{slide.subtitle}</p>
      <div className="mt-3 flex-1 space-y-1.5 overflow-hidden">
        {slide.awards.map((a, i) => (
          <AwardCard key={a.award_id} award={a} recap={recap} index={i} accent={p.accent} />
        ))}
      </div>
    </div>
  );
}

function Reality({ slide }: SlideProps) {
  const p = slide.palette!;
  const rows = (slide.rows ?? []).slice(0, 6);
  const tone: Record<string, string> = { happened: "✓", changed: "↺", skipped: "zzz", bonus: "+" };
  return (
    <div className="absolute inset-0 flex flex-col p-6 pt-14">
      <Kicker color={p.accent}>{slide.kicker}</Kicker>
      <h2 className="nst-display mt-2 text-[34px] font-black leading-none">{slide.title}</h2>
      <p className="mt-1 text-xs font-semibold opacity-75">{slide.subtitle}</p>
      <div className="mt-4 grid grid-cols-2 gap-x-3 text-[10px] font-black uppercase tracking-widest opacity-60">
        <span>The plan</span>
        <span>What happened</span>
      </div>
      <div className="mt-2 flex-1 space-y-2.5 overflow-hidden">
        {rows.map((r, i) => {
          const struck = r.status === "skipped" || r.status === "changed";
          return (
            <motion.div
              key={i}
              className="grid grid-cols-2 gap-x-3 border-t pt-2 text-[12px] leading-tight"
              style={{ borderColor: `${p.foreground}22` }}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 + i * 0.35 }}
            >
              <span className="relative font-semibold">
                {r.planned ?? <em className="opacity-60">not on the plan</em>}
                {struck && (
                  <motion.span
                    className="absolute left-0 top-1/2 h-[2px] origin-left"
                    style={{ background: p.accent, width: "100%" }}
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ delay: 0.8 + i * 0.35, duration: 0.4 }}
                  />
                )}
              </span>
              <span>
                <span className="mr-1 font-black" style={{ color: p.accent }}>
                  {tone[r.status] ?? "•"}
                </span>
                {r.actual}
                {r.note && <span className="mt-0.5 block text-[10px] italic opacity-70">{r.note}</span>}
              </span>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}

function Reel({ slide, recap, paused }: SlideProps) {
  const p = slide.palette!;
  const by = mediaById(recap);
  const items = slide.media_ids.map((id) => by[id]).filter(Boolean);
  const per = Math.max(1600, slide.duration_ms / Math.max(1, items.length));
  const [i, setI] = useState(0);
  useEffect(() => {
    if (paused || items.length < 2) return;
    const t = setTimeout(() => setI((x) => Math.min(items.length - 1, x + 1)), per);
    return () => clearTimeout(t);
  }, [i, paused, per, items.length]);
  const cur = items[i];
  return (
    <div className="absolute inset-0">
      {items.map((m, k) => (
        <motion.div key={m.media_id} className="absolute inset-0" animate={{ opacity: k === i ? 1 : 0 }} transition={{ duration: 0.5 }}>
          {Math.abs(k - i) <= 1 && <MediaFill media={m} kenBurns={k === i} paused={paused} quiet />}
        </motion.div>
      ))}
      <div className="absolute inset-0" style={{ background: `linear-gradient(180deg, ${p.background}CC 0%, transparent 30%, transparent 60%, ${p.background}EE 100%)` }} />
      <div className="absolute inset-x-0 top-0 p-7 pt-14">
        <Kicker color={p.accent}>{slide.kicker}</Kicker>
        <h2 className="nst-display mt-1 text-3xl font-black">{slide.title}</h2>
      </div>
      <div className="absolute inset-x-0 bottom-0 p-7 pb-12">
        <motion.p key={cur?.media_id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="nst-display text-2xl font-black leading-tight">
          {cur?.caption}
        </motion.p>
        <p className="mt-1 text-xs opacity-75">
          {cur?.kind === "video" ? "Clip" : "Photo"} by {nameOf(recap, cur?.contributed_by)}
        </p>
        <div className="mt-3 flex gap-1.5">
          {items.map((m, k) => (
            <span key={m.media_id} className="h-1.5 rounded-full transition-all" style={{ width: k === i ? 22 : 8, background: k === i ? p.accent : `${p.foreground}55` }} />
          ))}
        </div>
      </div>
    </div>
  );
}

function Friendship({ slide, recap }: SlideProps) {
  const media = mediaById(recap)[slide.media_ids[0]];
  const p = slide.palette!;
  return (
    <div className="absolute inset-0">
      {(media || slide.background_art) && <MediaFill media={media} kenBurns art={slide.background_art} />}
      <div className="absolute inset-0" style={{ background: `radial-gradient(120% 80% at 50% 30%, transparent 30%, ${p.background}F2 80%)` }} />
      <div className="absolute inset-x-0 bottom-0 space-y-3 p-7 pb-12">
        <Kicker color={p.accent}>{slide.kicker}</Kicker>
        <motion.p
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3, duration: 0.8, ease }}
          className="nst-quote text-[38px] italic leading-[1.02]"
        >
          {slide.title}
        </motion.p>
        {slide.subtitle && <p className="text-sm font-bold opacity-85">{slide.subtitle}</p>}
        {slide.body && (
          <motion.p initial={{ opacity: 0 }} animate={{ opacity: 0.8 }} transition={{ delay: 1.4 }} className="text-[13px] leading-snug">
            {slide.body}
          </motion.p>
        )}
      </div>
    </div>
  );
}

function NextAdventure({ slide }: SlideProps) {
  const p = slide.palette!;
  return (
    <div className="absolute inset-0 flex flex-col justify-center p-7">
      <svg className="absolute -right-24 -top-24 h-80 w-80 opacity-25" viewBox="0 0 200 200" aria-hidden>
        <motion.path
          d="M20 150 C 60 40, 120 40, 180 120"
          fill="none"
          stroke={p.foreground}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray="2 22"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 2 }}
        />
      </svg>
      <Kicker color={p.foreground}>{slide.kicker}</Kicker>
      <motion.h2
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8, ease }}
        className="nst-display mt-3 text-[58px] font-black leading-[0.9] tracking-tight"
      >
        {slide.title}
      </motion.h2>
      <p className="mt-4 text-base font-semibold opacity-85">{slide.subtitle}</p>
      <motion.a
        href="/synapse"
        onClick={(e) => e.stopPropagation()}
        onPointerDown={(e) => e.stopPropagation()}
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: [0.9, 1.04, 1] }}
        transition={{ delay: 1, duration: 0.6 }}
        className="relative z-20 mt-10 inline-flex items-center justify-center gap-2 rounded-full px-6 py-4 text-lg font-black"
        style={{ background: p.foreground, color: p.background }}
      >
        {slide.body ?? "Plan the next one"} <ArrowRight className="h-5 w-5" />
      </motion.a>
    </div>
  );
}

const COMPOSITIONS: Record<string, (p: SlideProps) => React.ReactElement> = {
  opening: Opening,
  how_it_started: HowItStarted,
  made_it_out: MadeItOut,
  numbers: Numbers,
  funniest_moment: Funniest,
  quote: Quote,
  awards: Awards,
  expectations_vs_reality: Reality,
  highlight_reel: Reel,
  friendship: Friendship,
  next_adventure: NextAdventure,
};

export function SlideView(props: SlideProps) {
  const C = COMPOSITIONS[props.slide.kind] ?? Opening;
  const p = props.slide.palette ?? { background: "#0B0B10", foreground: "#FFFFFF", accent: "#FF5A36" };
  // Text-first slides get their AI art as a dimmed backdrop; the palette overlay keeps text contrast (WCAG-checked).
  const backdrop = !PHOTO_SLIDES.has(props.slide.kind) ? shownArt(props.recap, props.slide) : null;
  return (
    <div className="absolute inset-0 overflow-hidden" style={{ background: p.background, color: p.foreground }}>
      {backdrop && (
        <>
          <ArtImage art={backdrop} kenBurns />
          <div className="absolute inset-0" style={{ background: `linear-gradient(180deg, ${p.background}C8, ${p.background}E6 45%, ${p.background}F2)` }} />
        </>
      )}
      <C {...props} slide={{ ...props.slide, palette: p }} />
    </div>
  );
}
