"use client";

// One page per plan, for everyone with the link. What you see depends on where you are:
// not joined -> join; joined -> your answers; answered -> who's in, the options, and the trip card.
// The organizer also gets the tools to add places and find options. Refreshes itself while the tab is open.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import EventCard from "@/components/atlas/EventCard";
import type { EventProposal, Ranked } from "@/components/atlas/types";
import {
  ApiError, choose, downloadIcs, forget, getPlan, interests as fetchInterests, leavePlan, makeRecap, rsvp, runPlanning,
  type EventView, type Interest, type PlanView,
} from "@/lib/plan-client";
import AnswerForm from "./AnswerForm";
import JoinCard from "./JoinCard";
import MemoriesCard from "./MemoriesCard";
import OptionsView from "./OptionsView";
import OrganizerPanel from "./OrganizerPanel";
import RecapView from "./RecapView";
import WaitingCard from "./WaitingCard";
import { ErrorLine, dateRange, link, secondary, usd } from "./ui";

const POLL_MS = 15_000;
const SHARE_NAMES: Record<string, string> = {
  lodging: "Place to stay", fuel: "Gas", transport: "Rental car", activities: "Things to do", food: "Food",
  tickets: "Tickets", rentals: "Gear rental", parking: "Parking", fees: "Fees", other: "Other",
};

// The event card speaks Atlas's EventProposal; build one from the plan's event view (people still in the plan only).
function asProposal(ev: EventView, names: Record<string, string>): EventProposal {
  const c = ev.option.candidate;
  return {
    event_id: ev.event_id, experience_id: "", group_id: "", title: c.accommodation?.name ?? ev.title,
    location: { name: ev.location },
    start: ev.start, end: ev.end, alternatives: [], price_per_person_estimate: ev.price_per_person,
    selected: { ...ev.option, candidate: { ...c, participants: c.participants.filter((u) => u in names) } },
    rsvps: ev.rsvps.map((r) => ({ event_id: ev.event_id, user_id: r.participant_id, status: r.status })),
    committed_count: ev.committed_count, min_participants: ev.min_participants, status: ev.status,
  };
}

export default function PlanPage({ id }: { id: string }) {
  const [view, setView] = useState<PlanView | null>(null);
  const [failure, setFailure] = useState<ApiError | null>(null);
  const [interestList, setInterestList] = useState<Interest[]>([]);
  const [editing, setEditing] = useState(false);
  const [finding, setFinding] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [rsvpBusy, setRsvpBusy] = useState(false);
  const [tripHappened, setTripHappened] = useState(false);
  const [making, setMaking] = useState(false);
  const [recapVersion, setRecapVersion] = useState(0);
  const [freshOptions, setFreshOptions] = useState(false);   // found again after a trip was sent: show them open
  const router = useRouter();

  // State is set only when the request answers (promise callbacks), never synchronously.
  const refresh = useCallback(() => getPlan(id).then(
    (v) => { setView(v); setFailure(null); },
    (err) => setFailure(err instanceof ApiError ? err : new ApiError("Couldn't reach Jump. Check your connection.", 0)),
  ), [id]);

  useEffect(() => {
    void refresh();
    fetchInterests().then(setInterestList).catch(() => undefined);
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") void refresh();
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  const report = (err: unknown) => setNotice(err instanceof ApiError ? err.message : "Couldn't reach Jump. Check your connection.");

  async function find() {
    setFinding(true);
    setNotice(null);
    try {
      const v = await runPlanning(id);
      setView(v);
      if (v.event && v.options) {
        setFreshOptions(true);
        requestAnimationFrame(() => document.getElementById("options")?.scrollIntoView({ behavior: "smooth", block: "start" }));
      }
    } catch (err) {
      report(err);
    } finally {
      setFinding(false);
    }
  }

  async function send(label: Ranked["label"]) {
    if (view?.event && !window.confirm("Send this option instead? It replaces the current trip card, and everyone answers again.")) return;
    setNotice(null);
    try {
      await choose(id, label);
      await refresh();
      requestAnimationFrame(() => document.getElementById("event")?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (err) {
      report(err);
    }
  }

  async function recapNow() {
    setMaking(true);
    setNotice(null);
    try {
      await makeRecap(id);
      await refresh();
      setRecapVersion((v) => v + 1);
      requestAnimationFrame(() => document.getElementById("recap")?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (err) {
      report(err);
    } finally {
      setMaking(false);
    }
  }

  async function leave() {
    if (!window.confirm("Leave this plan? Your answers, photos and messages in it are deleted.")) return;
    try {
      await leavePlan(id);
      forget(id);
      router.push("/");
    } catch (err) {
      report(err);
    }
  }

  if (!view) {
    if (!failure) return <p aria-busy className="px-5 py-10 text-fog sm:px-10">Loading the plan…</p>;
    return (
      <div className="mx-auto max-w-xl space-y-5 px-5 py-10">
        <h1 className="font-display text-4xl font-[900] [font-stretch:120%]">
          {failure.status === 404 ? "This plan isn't here" : "Couldn't load the plan"}
        </h1>
        <p className="text-paper/80">{failure.status === 404 ? "The link may be mistyped, or the organizer deleted the plan." : failure.message}</p>
        {failure.status === 404
          ? <Link href="/new" className={link}>Start a new plan</Link>
          : <button type="button" onClick={() => void refresh()} className={secondary}>Try again</button>}
      </div>
    );
  }

  const names = Object.fromEntries(view.participants.map((p) => [p.id, p.name]));
  const organizer = view.participants.find((p) => p.role === "organizer")?.name ?? "A friend";
  const me = view.me;
  // After the trip (or once the organizer says it happened): memories, then the recap.
  const afterTrip = !!view.event && (view.event.trip_over || tripHappened || (view.memory_count ?? 0) > 0 || !!view.recap_ready);
  const nights = view.nights_min != null
    ? `, ${view.nights_min === view.nights_max ? view.nights_min : `${view.nights_min} to ${view.nights_max}`} night${view.nights_max === 1 ? "" : "s"}` : "";

  return (
    <div className="mx-auto max-w-6xl space-y-12 px-5 py-8 sm:px-10">
      <header className="space-y-3">
        <p className="text-fog">{!me ? `${organizer} started a plan. Join to add your answers.` : view.is_organizer ? "Your plan" : `${organizer}'s plan`}</p>
        <h1 className="max-w-[20ch] font-display text-[clamp(2.3rem,6.5vw,4.6rem)] font-[900] leading-[0.94] tracking-[-0.03em] [font-stretch:120%]">
          {view.title}
        </h1>
        <p className="text-lg text-paper/80">
          {dateRange(view.date_start, view.date_end)}{nights}{view.origin ? `, from ${view.origin}` : ""}.
          {!me && ` ${view.participants.length} ${view.participants.length === 1 ? "person" : "people"} so far.`}
        </p>
      </header>

      <ErrorLine>{notice}</ErrorLine>

      {!me ? (
        <JoinCard view={view} onJoined={refresh} />
      ) : !me.answered || editing ? (
        <section aria-label="Your answers" className="space-y-4">
          {!me.answered && <p className="max-w-[52ch] text-lg">Hi {me.name}. A few quick questions and you&apos;re done.</p>}
          <AnswerForm planId={id} me={me} interests={interestList} dateStart={view.date_start} dateEnd={view.date_end}
            onSaved={async () => { setEditing(false); await refresh(); }} onCancel={me.answered ? () => setEditing(false) : undefined} />
        </section>
      ) : (
        <>
          {view.recap_ready && <RecapView planId={id} version={recapVersion} />}

          {view.event && (
            <section id="event" aria-label="The trip" className="grid scroll-mt-6 gap-8 lg:grid-cols-[minmax(0,28rem)_1fr]">
              <EventCard proposal={asProposal(view.event, names)} me={me.id} names={names} tz={view.tz} busy={rsvpBusy}
                lockedReason={view.event.invited ? null : "You joined after these options were found. Ask the organizer to find options again so you're included."}
                onRsvp={async (_who, status) => {
                  if (status === "pending") return;
                  setRsvpBusy(true);
                  try {
                    const out = await rsvp(id, status);
                    await refresh();
                    return out.change;
                  } catch (err) {
                    return err instanceof ApiError ? err.message : "Couldn't save that. Try again.";
                  } finally {
                    setRsvpBusy(false);
                  }
                }}
                onAddToCalendar={async () => {
                  try {
                    await downloadIcs(id);
                    return "Calendar invite downloaded.";
                  } catch (err) {
                    return err instanceof ApiError ? err.message : "Couldn't get the invite. Try again.";
                  }
                }} />
              <div className="space-y-4 self-start">
                {view.event.my_share != null && (
                  <div>
                    <p className="text-lg">Your share right now: <strong className="tabular-nums">{usd(view.event.my_share)}</strong></p>
                    <ul className="mt-2 space-y-1 text-sm text-fog">
                      {Object.entries(view.event.my_share_items).map(([k, v]) => (
                        <li key={k} className="flex max-w-xs justify-between gap-4"><span>{SHARE_NAMES[k] ?? k}</span><span className="tabular-nums">{usd(v)}</span></li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="max-w-[48ch] text-sm text-fog">
                  {view.event.status === "confirmed"
                    ? "It's on: enough people are in. Shared costs keep re-splitting as people join or drop out."
                    : `${view.event.min_participants - view.event.committed_count} more "I'm in" and it's on. Shared costs re-split as people join.`}
                </p>
              </div>
            </section>
          )}

          {afterTrip ? (
            <MemoriesCard planId={id} isOrganizer={!!view.is_organizer} onRecap={recapNow} making={making}
              hasRecap={!!view.recap_ready} />
          ) : view.event && view.is_organizer && (
            <div className="space-y-2">
              <button type="button" onClick={() => setTripHappened(true)} className={secondary}>Our trip happened</button>
              <p className="text-sm text-fog">Opens memories for photos and favorite messages (it opens by itself after the trip&apos;s dates).</p>
            </div>
          )}

          {view.options && view.event ? (
            <details id="options" open={freshOptions} className="scroll-mt-6 rounded-2xl px-4 py-3 ring-1 ring-rule open:pb-8">
              <summary className="cursor-pointer font-semibold focus-visible:outline-2 focus-visible:outline-paper">
                {freshOptions ? "Fresh options (the trip card stays until you send one of these)" : "The options you compared"}
              </summary>
              <div className="mt-6">
                <OptionsView options={view.options} names={names} tz={view.tz} isOrganizer={!!view.is_organizer}
                  finding={finding} onChoose={send} onFindAgain={find} />
              </div>
            </details>
          ) : view.options ? (
            <OptionsView options={view.options} names={names} tz={view.tz} isOrganizer={!!view.is_organizer} finding={finding}
              onChoose={send} onFindAgain={find} />
          ) : !view.event ? (
            <WaitingCard view={view} finding={finding} onFind={view.is_organizer ? find : undefined} />
          ) : view.is_organizer && (
            <WaitingCard view={view} finding={finding} onFind={find} again />
          )}

          {view.options && !view.event && !view.is_organizer && (
            <p className="text-fog">{organizer} will send one of these to the group.</p>
          )}

          <p className="flex flex-wrap gap-x-6 gap-y-2">
            <button type="button" onClick={() => setEditing(true)} className={link}>Edit my answers</button>
            {!view.is_organizer && <button type="button" onClick={() => void leave()} className={link}>Leave this plan</button>}
          </p>

          {view.is_organizer && (
            <section aria-labelledby="tools" className="space-y-6 border-t border-rule pt-10">
              <h2 id="tools" className="font-display text-3xl font-[800] [font-stretch:115%]">Organizer tools</h2>
              <OrganizerPanel view={view} interests={interestList} onChange={refresh} />
            </section>
          )}
        </>
      )}
    </div>
  );
}
