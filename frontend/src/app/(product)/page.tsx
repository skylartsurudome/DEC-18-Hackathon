// Jump's landing page: what it does, how a plan goes, what stays private, and one way in ("Start a plan").
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Jump: make it out of the group chat",
  description: "Drop one link in the group chat. Everyone answers in 30 seconds and Jump finds trips that fit every budget.",
};

const CHAT = [
  { who: "Maya", text: "ok we're actually doing big sur this time" },
  { who: "You", text: "down if it's cheap", me: true },
  { who: "Priya", text: "i can't do the 14th" },
  { who: "Sam", text: "who's driving tho" },
];

const STEPS = [
  { title: "Start a plan.", body: "Name it, pick a date range, and paste the group chat if you like. Jump reads the chat once to guess what everyone's into, then forgets it." },
  { title: "Send the link.", body: "Friends add their name, what they're into, the days they can't do and the most they'd spend. Only they can see their budget." },
  { title: "Get your options.", body: "Add the places you're looking at. Jump prices every combination of dates, places and cars, and shows you up to three that fit everyone." },
  { title: "Make it real.", body: "Friends tap I'm in and the costs re-split as people join. Everyone gets a calendar invite, and afterwards your photos become a recap story." },
];

const PROMISES = [
  { lead: "Your budget stays yours.", body: "Friends only ever see whether a plan fits everyone." },
  { lead: "Your chat isn't kept.", body: "It's read once to suggest interests and never saved." },
  { lead: "Your photos stay in the plan.", body: "Location data is stripped when you upload them." },
  { lead: "Nothing gets booked or paid.", body: "Jump finds the plan; you book the place once the group is in." },
  { lead: "Prices come from you.", body: "Jump never invents a price. Gas and fees count only when someone enters them." },
];

function StartButton() {
  return (
    <Link href="/new" className="inline-block rounded-full bg-signal px-7 py-3.5 text-lg font-bold text-night hover:bg-[#ff7350] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-paper">
      Start a plan
    </Link>
  );
}

export default function Home() {
  return (
    <main className="px-5 sm:px-10">
      <section className="mx-auto max-w-6xl pb-24 pt-12 lg:pt-16">
        <h1 className="text-balance font-display text-[clamp(3.2rem,9.2vw,6.6rem)] font-[900] leading-[0.88] tracking-[-0.035em] [font-stretch:125%]">
          Make it out of the group chat.
        </h1>
        <div className="mt-10 grid items-start gap-14 lg:grid-cols-2 lg:items-center">
          <div className="space-y-8 lg:pt-2">
            <p className="max-w-[34ch] text-xl leading-relaxed text-paper/85">
              Drop one link in the chat. Everyone answers in about 30 seconds, Jump works out trips that fit every
              budget, and your friends tap I&apos;m in.
            </p>
            <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
              <StartButton />
              <Link href="/demo" className="font-semibold text-lake underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-paper">
                See a sample plan
              </Link>
            </div>
          </div>
          <ChatToPlan />
        </div>
      </section>

      <section aria-labelledby="how" className="mx-auto max-w-6xl border-t border-rule py-20">
        <h2 id="how" className="font-display text-4xl font-[800] tracking-[-0.02em] [font-stretch:115%]">How it works</h2>
        <ol className="mt-10 grid gap-10 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.title} className="space-y-3">
              <span aria-hidden className="block font-display text-6xl font-[900] leading-none text-signal [font-stretch:125%]">{i + 1}</span>
              <p className="max-w-[36ch] leading-relaxed text-paper/80"><strong className="text-paper">{s.title}</strong> {s.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="private" className="mx-auto max-w-6xl border-t border-rule py-20">
        <div className="grid gap-10 lg:grid-cols-[1fr_1.4fr]">
          <h2 id="private" className="font-display text-4xl font-[800] tracking-[-0.02em] [font-stretch:115%]">
            What you can count on
          </h2>
          <ul className="space-y-5">
            {PROMISES.map((p) => (
              <li key={p.lead} className="max-w-[60ch] text-lg leading-relaxed text-paper/80">
                <strong className="text-paper">{p.lead}</strong> {p.body}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="mx-auto max-w-6xl border-t border-rule py-20">
        <p className="font-display text-[clamp(2.2rem,6vw,4rem)] font-[900] leading-[0.92] tracking-[-0.03em] [font-stretch:125%]">
          The trip you keep talking about.
        </p>
        <div className="mt-8"><StartButton /></div>
      </section>
    </main>
  );
}

// The one moving moment on the page: four chat messages arrive, then the plan they turned into. With reduced motion
// everything is simply shown. The plan is an example, and says so.
function ChatToPlan() {
  const delay = (i: number) => ({ animationDelay: `${250 + i * 420}ms` });
  return (
    <figure className="w-full max-w-md justify-self-center lg:justify-self-end" aria-label="Example: four messages in a group chat become a trip plan.">
      <ol className="space-y-2.5">
        {CHAT.map((m, i) => (
          <li key={m.who} className={`flex animate-[rise_480ms_ease-out_both] flex-col ${m.me ? "items-end" : "items-start"}`} style={delay(i)}>
            <span className="px-3 text-xs text-fog">{m.who}</span>
            <span className={`max-w-[85%] rounded-[20px] px-4 py-2.5 text-[15px] leading-snug ${m.me ? "rounded-br-md bg-[#2B3A4E]" : "rounded-bl-md bg-panel"}`}>
              {m.text}
            </span>
          </li>
        ))}
      </ol>
      <div className="mt-5 animate-[rise_600ms_cubic-bezier(.2,1.2,.4,1)_both] rounded-[26px] bg-panel p-5 ring-1 ring-edge" style={delay(CHAT.length + 0.6)}>
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="font-display text-3xl font-[900] leading-none tracking-[-0.02em] [font-stretch:120%]">Big Sur</p>
            <p className="mt-1.5 text-sm text-fog">Fri Mar 19 to Sun Mar 21, Ridge Yurts</p>
          </div>
          <span className="rounded-full bg-night px-2.5 py-1 text-xs text-fog">Example</span>
        </div>
        <div className="mt-5 flex items-end justify-between">
          <p><span className="font-display text-5xl font-[900] tabular-nums [font-stretch:110%]">$207</span>
            <span className="block text-sm text-fog">each, gas and dinner in</span></p>
          <p className="text-right text-sm text-fog"><span className="block font-display text-3xl font-[800] text-paper tabular-nums">4/5</span>are in</p>
        </div>
        <div className="mt-5 flex items-center gap-1.5 sm:gap-2" aria-hidden>
          {["Ma", "Yo", "Pr", "Sa", "Le"].map((x, i) => (
            <span key={x} className={`grid size-9 place-items-center rounded-full bg-night text-xs font-bold ring-2 sm:size-10 ${i < 4 ? "ring-signal" : "ring-edge"}`}>{x}</span>
          ))}
          <span className="ml-auto whitespace-nowrap rounded-full bg-signal px-4 py-2 font-bold text-night sm:px-5">I&apos;m in</span>
        </div>
      </div>
    </figure>
  );
}
