"use client";

// While answers come in: who's answered, the link to drop in the chat, and (for the organizer) "Find our options".
// With `again`, a trip was already sent and something changed since: the organizer can find options again.
import { useState } from "react";
import type { PlanView } from "@/lib/plan-client";
import { primary, secondary } from "./ui";

type Props = { view: PlanView; finding: boolean; onFind?: () => void; again?: boolean };

export default function WaitingCard({ view, finding, onFind, again = false }: Props) {
  const [copied, setCopied] = useState<string | null>(null);
  const answered = view.participants.filter((p) => p.answered).length;
  const places = view.places?.length ?? 0;
  const missing = [
    answered < 2 && `${2 - answered} more ${2 - answered === 1 ? "answer" : "answers"}`,
    places < 1 && "a place to stay",
  ].filter(Boolean) as string[];

  async function share() {
    const url = window.location.href;
    try {
      if (navigator.share) {
        await navigator.share({ title: view.title, text: `Answer for "${view.title}" on Jump`, url });
        return;
      }
      await navigator.clipboard.writeText(url);
      setCopied("Link copied. Drop it in the group chat.");
    } catch {
      setCopied(`Copy this link: ${url}`);
    }
  }

  return (
    <section aria-labelledby="waiting" className="space-y-5 rounded-[26px] bg-panel p-6 ring-1 ring-rule">
      <h2 id="waiting" className="font-display text-3xl font-[800] [font-stretch:115%]">
        {answered} of {view.participants.length} answered
      </h2>
      <ul className="flex flex-wrap gap-2">
        {view.participants.map((p) => (
          <li key={p.id} className={`rounded-full px-3 py-1 text-sm ring-1 ${p.answered ? "ring-signal" : "text-fog ring-edge"}`}>
            {p.name}{p.id === view.me?.id ? " (you)" : ""}<span className="sr-only">{p.answered ? ", answered" : ", hasn't answered"}</span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" onClick={share} className={secondary}>Share the link</button>
        {copied && <p role="status" className="text-sm">{copied}</p>}
      </div>
      {onFind && (
        <div className="space-y-2 border-t border-rule pt-5">
          <button type="button" onClick={onFind} disabled={finding || missing.length > 0} className={primary}>
            {finding ? "Working through every combination…" : again ? "Find options again" : "Find our options"}
          </button>
          <p className="text-sm text-fog">
            {missing.length ? `Needs ${missing.join(" and ")} first.`
              : again ? "Something changed since you sent the trip. New options use the latest answers, places and dates; the trip card stays until you send one of them."
              : "You can run it now or wait for more answers. People who haven't answered won't be in the numbers."}
          </p>
        </div>
      )}
    </section>
  );
}
