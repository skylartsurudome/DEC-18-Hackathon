"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Pause, Play, RotateCcw } from "lucide-react";

import { AiArtBadge, SampleBadge, SlideView } from "./slides";
import { mediaById, shownArt, slideUsesAiArt } from "./media";
import type { Recap, RecapSlide } from "./types";

type Props = {
  recap: Recap;
  slides: RecapSlide[];
  index: number;
  onIndex: (i: number) => void;
  externalPause?: boolean;
  className?: string;
  frameRef?: React.Ref<HTMLDivElement>;
};

/**
 * Full-screen vertical story player: segmented progress bars, tap left/right, swipe, hold to pause,
 * keyboard arrows + space. 9:16 centered on desktop, edge-to-edge on phones.
 */
export function StoryPlayer({ recap, slides, index, onIndex, externalPause = false, className = "", frameRef }: Props) {
  const [prog, setProg] = useState({ i: index, p: 0 });
  const progress = prog.i === index ? prog.p : 0;
  const progRef = useRef({ i: index, p: 0 });
  const [held, setHeld] = useState(false);
  const [userPaused, setUserPaused] = useState(false);
  const paused = held || userPaused || externalPause;
  const slide = slides[Math.min(index, slides.length - 1)];
  const last = index >= slides.length - 1;
  const down = useRef<{ x: number; y: number; t: number } | null>(null);
  const holdTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const go = useCallback(
    (d: number) => {
      const n = Math.max(0, Math.min(slides.length - 1, index + d));
      if (n !== index) onIndex(n);
    },
    [index, onIndex, slides.length],
  );

  // Timer: advance after slide.duration_ms of unpaused time (state updates only happen in rAF callbacks).
  useEffect(() => {
    if (!slide || paused) return;
    if (progRef.current.i !== index) progRef.current = { i: index, p: 0 };
    let raf = 0;
    let prev = performance.now();
    const tick = (t: number) => {
      const dt = t - prev;
      prev = t;
      const np = Math.min(1, progRef.current.p + dt / slide.duration_ms);
      progRef.current = { i: index, p: np };
      setProg(progRef.current);
      if (np >= 1) {
        if (!last) onIndex(index + 1);
        return;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [slide, paused, index, last, onIndex]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key === "ArrowRight") go(1);
      else if (e.key === "ArrowLeft") go(-1);
      else if (e.key === " ") {
        e.preventDefault();
        setUserPaused((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  const onPointerDown = (e: React.PointerEvent) => {
    down.current = { x: e.clientX, y: e.clientY, t: performance.now() };
    holdTimer.current = setTimeout(() => setHeld(true), 220);
  };
  const onPointerUp = (e: React.PointerEvent) => {
    if (holdTimer.current) clearTimeout(holdTimer.current);
    const start = down.current;
    down.current = null;
    const wasHeld = held;
    setHeld(false);
    if (!start || wasHeld) return;
    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) {
      go(dx < 0 ? 1 : -1);
      return;
    }
    const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
    go(e.clientX - rect.left < rect.width / 3 ? -1 : 1);
  };

  if (!slide) return null;
  const by = mediaById(recap);
  const aiArt = slideUsesAiArt(recap, slide);
  // When AI art fills in for a placeholder photo, the photo is not on screen: say "Sample data", not "Sample media".
  const slideHasSample = slide.media_ids.some((id) => by[id]?.is_demo_placeholder) && !shownArt(recap, slide);

  return (
    <div
      ref={frameRef}
      className={`nst-noise relative aspect-[9/16] w-full select-none overflow-hidden bg-black shadow-2xl sm:rounded-[28px] ${className}`}
      onPointerDown={onPointerDown}
      onPointerUp={onPointerUp}
      onPointerCancel={() => setHeld(false)}
      onContextMenu={(e) => e.preventDefault()}
      role="region"
      aria-roledescription="story"
      aria-label={`${recap.title}: slide ${index + 1} of ${slides.length}`}
    >
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.div
          key={slide.slide_id}
          className="absolute inset-0"
          initial={{ opacity: 0, scale: 1.04 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.98 }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
        >
          <SlideView slide={slide} recap={recap} paused={paused} />
        </motion.div>
      </AnimatePresence>

      {/* Progress bars */}
      <div className="pointer-events-none absolute inset-x-0 top-0 z-30 flex gap-1 p-3 pt-3">
        {slides.map((s, i) => (
          <div key={s.slide_id} className="h-[3px] flex-1 overflow-hidden rounded-full bg-white/30">
            <div
              className="h-full rounded-full bg-white"
              style={{ width: `${i < index ? 100 : i === index ? Math.round(progress * 100) : 0}%` }}
            />
          </div>
        ))}
      </div>
      <div className="absolute inset-x-0 top-6 z-30 flex items-center justify-between px-3">
        <div className="pointer-events-none flex gap-1.5">
          {(slideHasSample || recap.is_sample) && <SampleBadge label={slideHasSample ? "Sample media" : "Sample data"} />}
          {aiArt && <AiArtBadge />}
        </div>
        <button
          type="button"
          onPointerDown={(e) => e.stopPropagation()}
          onPointerUp={(e) => e.stopPropagation()}
          onClick={() => (last && progress >= 1 ? onIndex(0) : setUserPaused((v) => !v))}
          className="rounded-full bg-black/40 p-2 text-white backdrop-blur"
          aria-label={paused ? "Play" : "Pause"}
        >
          {last && progress >= 1 ? <RotateCcw className="h-4 w-4" /> : paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
        </button>
      </div>
    </div>
  );
}
