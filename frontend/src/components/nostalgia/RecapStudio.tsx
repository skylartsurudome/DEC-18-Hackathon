"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import {
  ArrowDown, ArrowUp, Check, CheckCheck, Code2, Download, Eye, EyeOff, FileJson, Image as ImageIcon, Link2, Loader2,
  MessageSquareOff, MessagesSquare, Pin, PinOff, Play, Share2, SlidersHorizontal, Sparkles, Trash2, Undo2,
} from "lucide-react";

import cachedHackathon from "./cached/hackathon.recap.json";
import cachedTahoe from "./cached/tahoe.recap.json";
import { displayFont, quoteFont } from "./fonts";
import { applyApprovals, mediaById, mediaUrl, nameOf } from "./media";
import { download, slideToPng } from "./exportPng";
import { StoryPlayer } from "./StoryPlayer";
import { emptyApprovals, type Approvals, type Recap, type RecapSlide } from "./types";

type SampleKey = "tahoe" | "hackathon";
type ExpKey = SampleKey | "pasted";
// Fictional example chat (also agents/nostalgia/fixtures/pasted/): shows the paste flow end to end.
const EXAMPLE_CHAT = `Dates: Mar 6-8 2027
[2/1/27, 9:14 PM] Ana: ok are we actually doing Joshua Tree or is this another group chat trip
[2/1/27, 9:15 PM] Ben: I'm in if someone else drives
[2/1/27, 9:16 PM] Dee: LET'S GO 🔥🔥
[3/6/27, 11:40 AM] Cy: we made it. Ben drove 40 under the whole way
[3/6/27, 11:41 AM] Ana: lmaooo
[3/6/27, 11:41 AM] Dee: 💀💀
[3/7/27, 6:45 AM] Cy: nobody got up for sunrise lol
[3/7/27, 6:46 AM] Ben: hahaha
[3/7/27, 9:00 PM] Ben: Ana's chili was elite
[3/8/27, 4:31 PM] Dee: can we do Big Sur next??`;
const SAMPLES: Record<SampleKey, { label: string; memoryUrl: string; cached: Recap }> = {
  tahoe: { label: "Tahoe trip (6 friends)", memoryUrl: "/fixtures/tahoe/completed_trip.json", cached: cachedTahoe as unknown as Recap },
  hackathon: { label: "Hackathon team (4)", memoryUrl: "/nostalgia/assets/hackathon.sample.json", cached: cachedHackathon as unknown as Recap },
};
const KIND_LABEL: Record<string, string> = {
  opening: "Opening", how_it_started: "How it started", made_it_out: "Made it out", numbers: "The numbers",
  funniest_moment: "Funniest moment", quote: "Quote", awards: "Awards", expectations_vs_reality: "Expectations vs reality",
  highlight_reel: "Highlight reel", friendship: "Friendship", next_adventure: "Next adventure",
};

type Source = "agent" | "cached";
type Tab = "play" | "edit" | "share";

export function RecapStudio({ embed = false }: { embed?: boolean }) {
  const [sample, setSample] = useState<ExpKey>("tahoe");
  const [pasteDraft, setPasteDraft] = useState("");
  const [pasteText, setPasteText] = useState<string | null>(null);
  const [pasteError, setPasteError] = useState<string | null>(null);
  const [viewer, setViewer] = useState<string>("");
  const [memory, setMemory] = useState<Record<string, unknown> | null>(null);
  const [memoryFailed, setMemoryFailed] = useState(false);
  const [recap, setRecap] = useState<Recap | null>(null);
  const [source, setSource] = useState<Source>("agent");
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const [approvals, setApprovals] = useState<Approvals>(emptyApprovals());
  const [index, setIndex] = useState(0);
  const [tab, setTab] = useState<Tab>("play");
  const [toast, setToast] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const frameRef = useRef<HTMLDivElement>(null);

  // Read ?sample= & ?viewer= once (client-only; keeps the page static).
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const s = q.get("sample");
    /* eslint-disable react-hooks/set-state-in-effect -- one-time sync from the URL (an external system) */
    if (s === "hackathon" || s === "tahoe") setSample(s);
    setViewer(q.get("viewer") ?? "");
    setReady(true);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, []);

  useEffect(() => {
    if (!ready || sample === "pasted") return;
    let cancelled = false;
    fetch(SAMPLES[sample].memoryUrl)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((m) => !cancelled && setMemory(m))
      .catch(() => !cancelled && setMemoryFailed(true));
    return () => {
      cancelled = true;
    };
  }, [sample, ready]);

  const mediaKey = `${approvals.removed_media_ids.join(",")}|${approvals.pinned_media_ids.join(",")}`;
  const pasted = sample === "pasted";
  const requestKey = pasted
    ? `pasted|${viewer}|${pasteText?.length ?? 0}|${pasteText?.slice(0, 64) ?? ""}|${pasteText?.slice(-64) ?? ""}`
    : `${sample}|${viewer}|${mediaKey}|${memory ? "m" : memoryFailed ? "x" : "-"}`;
  const loading = pasted && !pasteText ? false : loadedKey !== requestKey;

  // Pasted chat -> NostalgiaChatPaste (needs the live agent; there is no offline fallback for someone's own chat).
  useEffect(() => {
    if (!ready || !pasted || !pasteText) return;
    let cancelled = false;
    const key = requestKey;
    const body = JSON.stringify({ contract: "NostalgiaChatPaste", payload: { text: pasteText, viewer_user_id: viewer || null, max_slides: 12 } });
    fetch("/api/agents/nostalgia", { method: "POST", headers: { "content-type": "application/json" }, body })
      .then((r) => r.json())
      .then((data) => {
        if (!data.ok) throw new Error(data.error ?? "agent error");
        if (cancelled) return;
        setRecap(data.payload as Recap);
        setSource("agent");
        setPasteError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setRecap(null);
        setPasteError(/fetch|502|ECONN|offline/i.test(String(err)) ? "The Nostalgia agent is offline, so your chat can't be read right now. Start it with bash scripts/run-agent.sh nostalgia." : `Couldn't read that chat: ${String(err).slice(0, 160)}`);
      })
      .finally(() => !cancelled && setLoadedKey(key));
    return () => {
      cancelled = true;
    };
  }, [ready, pasted, pasteText, requestKey]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!ready || pasted || (memory === null && !memoryFailed)) return;
    let cancelled = false;
    const key = requestKey;
    const body = JSON.stringify({
      contract: "NostalgiaInput",
      payload: {
        memory,
        viewer_user_id: viewer || null,
        max_slides: 12,
        approvals: { ...emptyApprovals(), removed_media_ids: approvals.removed_media_ids, pinned_media_ids: approvals.pinned_media_ids },
      },
    });
    const request = memory
      ? fetch("/api/agents/nostalgia", { method: "POST", headers: { "content-type": "application/json" }, body }).then((r) => r.json())
      : Promise.reject(new Error("sample memory unavailable"));
    request
      .then((data) => {
        if (!data.ok) throw new Error(data.error ?? "agent error");
        if (cancelled) return;
        setRecap(data.payload as Recap);
        setSource("agent");
      })
      .catch(() => {
        if (cancelled) return;
        setRecap(SAMPLES[sample as SampleKey].cached);
        setSource("cached");
      })
      .finally(() => !cancelled && setLoadedKey(key));
    return () => {
      cancelled = true;
    };
  }, [ready, memory, memoryFailed, requestKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const chooseSample = (k: ExpKey) => {
    setSample(k);
    setViewer("");
    if (k === "pasted") {
      setRecap(null);
      setPasteText(null);
      setPasteError(null);
    }
    setMemory(null);
    setMemoryFailed(false);
    setApprovals(emptyApprovals());
    setIndex(0);
  };

  const slides = useMemo(() => (recap ? applyApprovals(recap, approvals) : []), [recap, approvals]);
  const cur = slides[Math.min(index, Math.max(0, slides.length - 1))];
  const allApproved = slides.length > 0 && slides.every((s) => s.approved);

  const flash = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2200);
  };
  const toggle = (key: keyof Approvals, id: string) =>
    setApprovals((a) => ({ ...a, [key]: a[key].includes(id) ? a[key].filter((x) => x !== id) : [...a[key], id] }));
  const move = (id: string, d: number) => {
    const ids = slides.filter((s) => s.kind !== "opening" && s.kind !== "next_adventure").map((s) => s.slide_id);
    const i = ids.indexOf(id);
    const j = i + d;
    if (i < 0 || j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    setApprovals((a) => ({ ...a, slide_order: ids }));
  };

  const people = recap?.people ?? [];
  const fontVars = `nst-root ${displayFont.variable} ${quoteFont.variable}`;

  if (embed) {
    return (
      <div className={`${fontVars} grid min-h-dvh place-items-center bg-black`}>
        <div className="w-[min(100vw,calc(100dvh*9/16))]">
          {recap ? <StoryPlayer recap={recap} slides={slides} index={index} onIndex={setIndex} /> : <Loader2 className="mx-auto h-6 w-6 animate-spin text-white" />}
        </div>
      </div>
    );
  }

  return (
    <div className={`${fontVars} nst-stage min-h-dvh text-white`}>
      <div className="mx-auto flex max-w-6xl flex-col items-center gap-6 sm:px-6 sm:py-8 lg:flex-row lg:items-start lg:justify-center lg:gap-10">
        {/* Player */}
        <div className="w-full sm:w-[min(100%,calc(88dvh*9/16))] lg:sticky lg:top-8">
          {recap && cur ? (
            <StoryPlayer recap={recap} slides={slides} index={index} onIndex={setIndex} externalPause={tab !== "play"} frameRef={frameRef} />
          ) : (
            <div className="grid aspect-[9/16] w-full place-items-center rounded-[28px] bg-neutral-900">
              {pasted && !loading ? (
                <div className="space-y-3 p-8 text-center">
                  <MessagesSquare className="mx-auto h-10 w-10 text-[#FF5A36]" />
                  <p className="nst-display text-2xl font-black">Paste your group chat</p>
                  <p className="text-sm text-neutral-400">Your recap is built from your own messages: how it started, the funniest moment, awards and where you go next.</p>
                </div>
              ) : (
                <Loader2 className="h-6 w-6 animate-spin text-neutral-400" />
              )}
            </div>
          )}
        </div>

        {/* Studio panel */}
        <aside className="w-full max-w-md space-y-5 px-5 pb-16 sm:px-0">
          <header className="space-y-2">
            <p className="text-xs font-black uppercase tracking-[0.3em] text-[#FF5A36]">Jump · Nostalgia</p>
            <h1 className="nst-display text-4xl font-black leading-[0.95]">The trip, remembered.</h1>
            <p className="text-sm text-neutral-400">
              Photos, videos and the group chat become a story people actually want to share. Private until everyone approves.
            </p>
          </header>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className={`rounded-full px-2.5 py-1 font-bold ${source === "agent" ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-300"}`}>
              {loading ? "Generating…" : pasted ? (recap ? "Built from your chat by the live agent" : "Waiting for your chat") : source === "agent" ? "Live from the Nostalgia agent" : "Agent offline: cached engine output"}
            </span>
            {recap?.is_sample && <span className="rounded-full bg-white/10 px-2.5 py-1 font-bold">Sample data · fictional people · placeholder media</span>}
          </div>

          <div className="grid grid-cols-2 gap-2">
            <label className="space-y-1 text-xs text-neutral-400">
              <span>Experience</span>
              <select
                value={sample}
                onChange={(e) => chooseSample(e.target.value as ExpKey)}
                className="w-full rounded-xl bg-neutral-900 px-3 py-2 text-sm text-white ring-1 ring-white/10"
              >
                <option value="pasted">Your group chat (paste)</option>
                {Object.entries(SAMPLES).map(([k, v]) => (
                  <option key={k} value={k}>
                    Sample: {v.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-xs text-neutral-400">
              <span>Whose cut?</span>
              <select
                value={viewer}
                onChange={(e) => setViewer(e.target.value)}
                className="w-full rounded-xl bg-neutral-900 px-3 py-2 text-sm text-white ring-1 ring-white/10"
                disabled={source === "cached"}
              >
                <option value="">The whole group</option>
                {people.map((p) => (
                  <option key={p.user_id} value={p.user_id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {pasted && (
            <section className="space-y-2 rounded-2xl bg-neutral-900 p-3 ring-1 ring-white/10">
              <textarea
                value={pasteDraft}
                onChange={(e) => setPasteDraft(e.target.value)}
                rows={8}
                spellCheck={false}
                placeholder={"Ana: ok are we actually doing this trip?\nBen: I'm in if someone else drives\n…\n\n(Optional) Dates: Mar 6-8 2027"}
                className="w-full resize-y rounded-xl bg-black/40 p-3 font-mono text-xs text-white ring-1 ring-white/10 placeholder:text-neutral-600 focus:outline-none focus:ring-[#FF5A36]/60"
                aria-label="Paste your group chat"
              />
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={pasteDraft.trim().length < 10 || loading}
                  onClick={() => {
                    setPasteText(pasteDraft.trim());
                    setApprovals(emptyApprovals());
                    setIndex(0);
                  }}
                  className="flex items-center gap-1.5 rounded-full bg-[#FF5A36] px-4 py-2 text-sm font-black text-black disabled:opacity-40"
                >
                  <Sparkles className="h-4 w-4" /> Build my recap
                </button>
                <button type="button" onClick={() => setPasteDraft(EXAMPLE_CHAT)} className="rounded-full px-3 py-2 text-xs font-bold text-neutral-300 ring-1 ring-white/15 hover:bg-white/5">
                  Use an example chat
                </button>
              </div>
              <p className="text-[11px] leading-snug text-neutral-500">
                Paste lines like <code>Name: message</code> (WhatsApp/iMessage exports work; timestamps optional). Sent only to the Nostalgia agent to build your private recap, not stored. Reactions count only if the paste shows them.
              </p>
              {pasteError && <p className="text-xs font-semibold text-amber-300">{pasteError}</p>}
            </section>
          )}

          <nav className="flex gap-1 rounded-2xl bg-neutral-900 p-1 ring-1 ring-white/10">
            {([
              ["play", Play, "Story"],
              ["edit", SlidersHorizontal, "Edit & approve"],
              ["share", Share2, "Share"],
            ] as const).map(([k, Icon, label]) => (
              <button
                key={k}
                type="button"
                onClick={() => setTab(k)}
                className={`flex flex-1 items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-sm font-bold transition ${tab === k ? "bg-white text-black" : "text-neutral-300 hover:bg-white/5"}`}
              >
                <Icon className="h-4 w-4" /> {label}
              </button>
            ))}
          </nav>

          {tab === "play" && cur && recap && <WhyPanel slide={cur} recap={recap} />}
          {tab === "edit" && recap && (
            <EditPanel
              recap={recap}
              slides={slides}
              approvals={approvals}
              onToggle={toggle}
              onMove={move}
              onJump={(i) => setIndex(i)}
              mediaDisabled={source === "cached"}
              loading={loading}
            />
          )}
          {tab === "share" && recap && cur && (
            <SharePanel
              recap={recap}
              slides={slides}
              cur={cur}
              allApproved={allApproved}
              sample={sample}
              viewer={viewer}
              pasted={pasted}
              onApproveAll={() => setApprovals((a) => ({ ...a, approved_slide_ids: Array.from(new Set([...a.approved_slide_ids, ...slides.map((s) => s.slide_id)])) }))}
              flash={flash}
            />
          )}
        </aside>
      </div>
      {toast && (
        <div className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-full bg-white px-4 py-2 text-sm font-bold text-black shadow-xl">{toast}</div>
      )}
    </div>
  );
}

function WhyPanel({ slide, recap }: { slide: RecapSlide; recap: Recap }) {
  const by = mediaById(recap);
  return (
    <section className="space-y-3 rounded-2xl bg-neutral-900/80 p-4 ring-1 ring-white/10">
      <p className="text-xs font-black uppercase tracking-widest text-neutral-400">
        Slide {slide.order + 1} · {KIND_LABEL[slide.kind] ?? slide.kind} · how we know
      </p>
      {slide.stats.length > 0 && (
        <ul className="space-y-1.5 text-sm">
          {slide.stats.map((s) => (
            <li key={s.label}>
              <span className="font-bold">{s.value}</span> {s.label}
              <code className="block text-[11px] text-neutral-500">{s.derived_from}</code>
            </li>
          ))}
        </ul>
      )}
      {slide.awards.length > 0 && (
        <ul className="space-y-1.5 text-sm">
          {slide.awards.map((a) => (
            <li key={a.award_id}>
              <span className="font-bold">{a.title}</span>: {nameOf(recap, a.recipient_id)}. <span className="text-neutral-400">{a.reason}</span>
            </li>
          ))}
        </ul>
      )}
      <ul className="space-y-1 text-[13px] text-neutral-300">
        {slide.evidence.slice(0, 6).map((e, i) => (
          <li key={i} className="flex gap-2">
            <span className="shrink-0 rounded bg-white/10 px-1.5 text-[10px] font-bold uppercase leading-5 text-neutral-400">{e.source_type.replace("_", " ")}</span>
            <span className="truncate">{e.quote ?? by[e.source_id]?.caption ?? e.source_id}</span>
          </li>
        ))}
      </ul>
      {slide.kind === "funniest_moment" && recap.report?.funniest_ranking?.length ? (
        <details className="text-xs text-neutral-400">
          <summary className="cursor-pointer font-bold text-neutral-300">Why this was the funniest</summary>
          <p className="mt-2">Score: reactions 35%, laughing share 25%, humor markers 10%, linked photo 15%, plan-vs-reality or approved quote 15%. Ties: laughs, then linked media, then time. Never list order.</p>
          <ul className="mt-2 space-y-1">
            {recap.report.funniest_ranking.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </details>
      ) : null}
      <p className="text-[11px] text-neutral-500">Tap the right side to advance, left to go back, hold to pause. Arrow keys and space work too.</p>
    </section>
  );
}

function EditPanel({
  recap, slides, approvals, onToggle, onMove, onJump, mediaDisabled, loading,
}: {
  recap: Recap;
  slides: RecapSlide[];
  approvals: Approvals;
  onToggle: (k: keyof Approvals, id: string) => void;
  onMove: (id: string, d: number) => void;
  onJump: (i: number) => void;
  mediaDisabled: boolean;
  loading: boolean;
}) {
  const shown = new Set(slides.map((s) => s.slide_id));
  const removed = recap.slides.filter((s) => !shown.has(s.slide_id));
  const awards = recap.slides.flatMap((s) => s.awards);
  return (
    <section className="space-y-5">
      <div className="space-y-2">
        <p className="text-xs font-black uppercase tracking-widest text-neutral-400">Slides · approve, reorder, remove</p>
        <ul className="space-y-1.5">
          {slides.map((s, i) => {
            const fixed = s.kind === "opening" || s.kind === "next_adventure";
            const rejected = approvals.rejected_caption_slide_ids.includes(s.slide_id);
            return (
              <li key={s.slide_id} className="flex items-center gap-2 rounded-xl bg-neutral-900 p-2 ring-1 ring-white/10">
                <button type="button" onClick={() => onJump(i)} className="h-9 w-6 shrink-0 rounded-md" style={{ background: s.palette?.background, boxShadow: `inset 0 0 0 2px ${s.palette?.accent}` }} aria-label="Preview slide" />
                <button type="button" onClick={() => onJump(i)} className="min-w-0 flex-1 text-left">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-neutral-500">{KIND_LABEL[s.kind]}</p>
                  <p className="truncate text-sm font-semibold">{s.kind === "quote" && s.quote ? `“${s.quote.text}”` : s.title}</p>
                </button>
                {!fixed && (
                  <>
                    <IconBtn label="Move up" onClick={() => onMove(s.slide_id, -1)}><ArrowUp className="h-4 w-4" /></IconBtn>
                    <IconBtn label="Move down" onClick={() => onMove(s.slide_id, 1)}><ArrowDown className="h-4 w-4" /></IconBtn>
                  </>
                )}
                {(s.caption || s.body || ["funniest_moment", "friendship"].includes(s.kind)) && (
                  <IconBtn label={rejected ? "Restore caption" : "Reject caption"} active={rejected} onClick={() => onToggle("rejected_caption_slide_ids", s.slide_id)}>
                    <MessageSquareOff className="h-4 w-4" />
                  </IconBtn>
                )}
                {!fixed && (
                  <IconBtn label="Remove slide" onClick={() => onToggle("removed_slide_ids", s.slide_id)}><Trash2 className="h-4 w-4" /></IconBtn>
                )}
                <IconBtn label={s.approved ? "Approved" : "Approve"} active={s.approved} onClick={() => onToggle("approved_slide_ids", s.slide_id)}>
                  <Check className="h-4 w-4" />
                </IconBtn>
              </li>
            );
          })}
        </ul>
        {removed.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {removed.map((s) => (
              <button key={s.slide_id} type="button" onClick={() => onToggle("removed_slide_ids", s.slide_id)} className="flex items-center gap-1 rounded-full bg-white/5 px-3 py-1 text-xs text-neutral-300 ring-1 ring-white/10">
                <Undo2 className="h-3 w-3" /> {KIND_LABEL[s.kind]}
              </button>
            ))}
          </div>
        )}
      </div>

      {awards.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-black uppercase tracking-widest text-neutral-400">Awards · every one is removable</p>
          <div className="flex flex-wrap gap-2">
            {awards.map((a) => {
              const off = approvals.removed_award_ids.includes(a.award_id);
              return (
                <button key={a.award_id} type="button" onClick={() => onToggle("removed_award_ids", a.award_id)} className={`rounded-full px-3 py-1.5 text-xs font-semibold ring-1 transition ${off ? "bg-transparent text-neutral-500 line-through ring-white/10" : "bg-white/10 ring-white/20"}`}>
                  {a.title} · {nameOf(recap, a.recipient_id)}
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="space-y-2">
        <p className="flex items-center gap-2 text-xs font-black uppercase tracking-widest text-neutral-400">
          Photos & videos · pin or remove {loading && <Loader2 className="h-3 w-3 animate-spin" />}
        </p>
        {mediaDisabled && <p className="text-xs text-amber-300">Start the agent (bash scripts/run-agent.sh nostalgia) to re-run the story without a photo.</p>}
        <div className="grid grid-cols-4 gap-2">
          {(recap.media ?? []).concat([]).map((m) => {
            const pinned = approvals.pinned_media_ids.includes(m.media_id);
            const url = mediaUrl(m.uri);
            return (
              <div key={m.media_id} className="group relative aspect-square overflow-hidden rounded-lg bg-neutral-800" title={m.caption ?? ""}>
                {url && /\.(svg|png|jpe?g|webp|gif)$/i.test(m.uri) ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={url} alt={m.caption ?? ""} className="h-full w-full object-cover" />
                ) : (
                  <div className="h-full w-full" style={{ background: `linear-gradient(135deg, ${m.colors[0] ?? "#333"}, ${m.colors[1] ?? "#111"})` }} />
                )}
                <div className="absolute inset-x-0 bottom-0 flex justify-between bg-black/60 p-1">
                  <button type="button" disabled={mediaDisabled} onClick={() => onToggle("pinned_media_ids", m.media_id)} aria-label={pinned ? "Unpin" : "Pin"} className={pinned ? "text-[#FF5A36]" : "text-white"}>
                    {pinned ? <PinOff className="h-3.5 w-3.5" /> : <Pin className="h-3.5 w-3.5" />}
                  </button>
                  <button type="button" disabled={mediaDisabled} onClick={() => onToggle("removed_media_ids", m.media_id)} aria-label="Remove from recap" className="text-white">
                    <EyeOff className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
        {approvals.removed_media_ids.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {approvals.removed_media_ids.map((id) => (
              <button key={id} type="button" onClick={() => onToggle("removed_media_ids", id)} className="flex items-center gap-1 rounded-full bg-white/5 px-3 py-1 text-xs text-neutral-300 ring-1 ring-white/10">
                <Eye className="h-3 w-3" /> restore {id}
              </button>
            ))}
          </div>
        )}
        <p className="text-[11px] text-neutral-500">Removing a photo re-runs the engine, so stats, awards and the reel are recomputed without it.</p>
      </div>
    </section>
  );
}

function SharePanel({
  recap, slides, cur, allApproved, sample, viewer, pasted, onApproveAll, flash,
}: {
  recap: Recap;
  slides: RecapSlide[];
  cur: RecapSlide;
  allApproved: boolean;
  sample: string;
  viewer: string;
  pasted: boolean;
  onApproveAll: () => void;
  flash: (m: string) => void;
}) {
  const approvedCount = slides.filter((s) => s.approved).length;
  const params = new URLSearchParams({ sample, ...(viewer ? { viewer } : {}) }).toString();
  const origin = typeof window !== "undefined" ? window.location.origin : "";
  return (
    <section className="space-y-4">
      <div className="rounded-2xl bg-neutral-900 p-4 ring-1 ring-white/10">
        <p className="text-sm font-bold">{approvedCount} of {slides.length} slides approved</p>
        <p className="mt-1 text-xs text-neutral-400">
          Recaps are private by default. Nothing leaves this device until every slide is approved, and nothing is ever posted automatically.
        </p>
        {!allApproved && (
          <button type="button" onClick={onApproveAll} className="mt-3 flex items-center gap-2 rounded-full bg-white px-4 py-2 text-sm font-black text-black">
            <CheckCheck className="h-4 w-4" /> I reviewed it: approve all
          </button>
        )}
      </div>
      <div className={`grid gap-2 ${allApproved ? "" : "pointer-events-none opacity-40"}`}>
        <ShareBtn
          icon={<ImageIcon className="h-4 w-4" />}
          label="Download this slide (PNG 1080×1920)"
          onClick={async () => {
            const b = await slideToPng(recap, cur);
            if (b) download(b, `${recap.recap_id}_${cur.order + 1}_${cur.kind}.png`);
            flash("Slide saved");
          }}
        />
        <ShareBtn
          icon={<FileJson className="h-4 w-4" />}
          label="Download recap JSON"
          onClick={() => {
            const data = { ...recap, slides };
            download(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }), `${recap.recap_id}.json`);
            flash("JSON saved");
          }}
        />
        {pasted ? (
          <p className="rounded-xl bg-neutral-900 px-4 py-3 text-xs text-neutral-400 ring-1 ring-white/10">
            Links and embeds aren&apos;t offered for pasted chats: your chat isn&apos;t stored anywhere, so there is nothing to link to. Download the slides or JSON instead.
          </p>
        ) : (
          <>
        <ShareBtn
          icon={<Link2 className="h-4 w-4" />}
          label="Copy private link"
          onClick={async () => {
            await navigator.clipboard.writeText(`${origin}/nostalgia?${params}#${recap.recap_id}`);
            flash("Link copied");
          }}
        />
        <ShareBtn
          icon={<Code2 className="h-4 w-4" />}
          label="Copy embed code"
          onClick={async () => {
            await navigator.clipboard.writeText(`<iframe src="${origin}/nostalgia/embed?${params}" width="360" height="640" style="border:0;border-radius:24px" allow="autoplay"></iframe>`);
            flash("Embed code copied");
          }}
        />
          </>
        )}
      </div>
      <p className="flex items-center gap-1.5 text-[11px] text-neutral-500">
        <Download className="h-3 w-3" /> Server-side exports (all cards + vertical story video): python agents/nostalgia/scripts/export_recap.py
      </p>
    </section>
  );
}

function ShareBtn({ icon, label, onClick }: { icon: React.ReactNode; label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="flex items-center gap-3 rounded-xl bg-neutral-900 px-4 py-3 text-left text-sm font-semibold ring-1 ring-white/10 transition hover:bg-neutral-800">
      {icon} {label}
    </button>
  );
}

function IconBtn({ children, label, onClick, active = false }: { children: React.ReactNode; label: string; onClick: () => void; active?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className={`grid h-8 w-8 shrink-0 place-items-center rounded-lg transition ${active ? "bg-[#FF5A36] text-black" : "text-neutral-400 hover:bg-white/10 hover:text-white"}`}
    >
      {children}
    </button>
  );
}
