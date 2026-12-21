"use client";

// The group's recap story, played with Nostalgia's story player. Photos come through fresh signed links.
import "@/components/nostalgia/nostalgia.css";
import { useEffect, useState } from "react";
import { displayFont, quoteFont } from "@/components/nostalgia/fonts";
import { StoryPlayer } from "@/components/nostalgia/StoryPlayer";
import type { Recap } from "@/components/nostalgia/types";
import { ApiError, getRecap, refreshLinksEvery } from "@/lib/plan-client";

export default function RecapView({ planId, version }: { planId: string; version: number }) {
  const [recap, setRecap] = useState<Recap | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [index, setIndex] = useState(0);

  useEffect(() => {
    let alive = true;
    // `fresh`: a new recap starts from its first slide; a refresh (new photo links) keeps your place.
    const load = (fresh: boolean) => getRecap(planId).then(
      (r) => { if (alive) { setRecap(r as unknown as Recap); if (fresh) setIndex(0); setError(null); } },
      (err) => { if (alive && fresh) setError(err instanceof ApiError ? err.message : "Couldn't load the recap."); },
    );
    void load(true);
    const stop = refreshLinksEvery(() => void load(false));   // photo links expire after an hour
    return () => { alive = false; stop(); };
  }, [planId, version]);

  return (
    <section aria-labelledby="recap" className="space-y-4">
      <h2 id="recap" className="font-display text-3xl font-[800] [font-stretch:115%]">Your recap</h2>
      {error && <p className="text-fog">{error}</p>}
      {recap && (
        <div className={`nst-root ${displayFont.variable} ${quoteFont.variable} w-[min(100%,calc(82dvh*9/16))]`}>
          <StoryPlayer recap={recap} slides={recap.slides} index={index} onIndex={setIndex} />
        </div>
      )}
      {!recap && !error && <p className="text-fog">Loading the recap…</p>}
    </section>
  );
}
