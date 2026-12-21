"use client";

// After the trip: everyone adds photos and favorite messages (private to the plan); the organizer turns them into
// the recap story. Photos lose their location data on upload.
import { useCallback, useEffect, useState } from "react";
import { ApiError, addMessage, addPhoto, deleteMemory, listMemories, refreshLinksEvery, type Memory } from "@/lib/plan-client";
import { ErrorLine, input, link, primary, secondary } from "./ui";

type Props = { planId: string; isOrganizer: boolean; onRecap: () => Promise<void>; making: boolean; hasRecap: boolean };

export default function MemoriesCard({ planId, isOrganizer, onRecap, making, hasRecap }: Props) {
  const [items, setItems] = useState<Memory[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => listMemories(planId).then(setItems, () => undefined), [planId]);
  useEffect(() => {
    void load();
    return refreshLinksEvery(() => void load());   // photo links expire after an hour
  }, [load]);

  async function run(what: string, fn: () => Promise<unknown>) {
    setBusy(what);
    setError(null);
    try {
      await fn();
      await load();
      return true;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save. Check your connection and try again.");
      return false;
    } finally {
      setBusy(null);
    }
  }

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    for (const f of Array.from(files)) {
      if (!(await run("photo", () => addPhoto(planId, f)))) break;
    }
  }

  const photos = items.filter((m) => m.kind === "photo");
  const notes = items.filter((m) => m.kind === "text");

  return (
    <section aria-labelledby="memories" className="space-y-6">
      <div className="space-y-2">
        <h2 id="memories" className="font-display text-3xl font-[800] [font-stretch:115%]">Memories</h2>
        <p className="max-w-[60ch] text-paper/80">
          Add photos and favorite messages from the trip. Only people in this plan can see them, and location data is
          removed from photos when you upload them.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="photos" className={`${primary} cursor-pointer has-[:focus-visible]:outline-2`}>
          {busy === "photo" ? "Uploading…" : "Add photos"}
        </label>
        <input id="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={busy === "photo"}
          className="sr-only" onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} />
        <span className="text-sm text-fog">JPEG, PNG or WebP, up to 10 MB each.</span>
      </div>

      <form className="max-w-xl space-y-2" onSubmit={async (e) => {
        e.preventDefault();
        if (await run("text", () => addMessage(planId, text.trim()))) setText("");
      }}>
        <label htmlFor="favorite" className="block font-semibold">A favorite message</label>
        <textarea id="favorite" rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)}
          placeholder="Sam: I'm never driving the cliff road again" className={input} aria-describedby="favorite-hint" />
        <p id="favorite-hint" className="text-sm text-fog">Write it as &quot;Name: what they said&quot; to credit them.</p>
        <button type="submit" disabled={!text.trim() || busy === "text"} className={secondary}>
          {busy === "text" ? "Adding…" : "Add message"}
        </button>
      </form>

      <ErrorLine>{error}</ErrorLine>

      {photos.length > 0 && (
        <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6">
          {photos.map((m) => (
            <li key={m.id} className="group relative aspect-square overflow-hidden rounded-xl bg-panel">
              {/* Plain <img>: these are private photos behind short-lived signed links; an image optimizer would
                  cache copies outside the plan. */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {m.url && <img src={m.url} alt={`Photo from ${m.by ?? "someone"}`} loading="lazy" className="size-full object-cover" />}
              {(m.mine || isOrganizer) && (
                <button type="button" onClick={() => void run("delete", () => deleteMemory(planId, m.id))}
                  className="absolute right-1.5 top-1.5 rounded-full bg-night/80 px-2 py-1 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-paper"
                  aria-label={`Remove the photo from ${m.by ?? "someone"}`}>
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {notes.length > 0 && (
        <ul className="max-w-2xl space-y-2">
          {notes.map((m) => (
            <li key={m.id} className="flex items-start justify-between gap-3 rounded-2xl bg-panel px-4 py-3">
              <p><span className="text-paper/90">{m.text}</span> <span className="text-sm text-fog">added by {m.by ?? "someone"}</span></p>
              {(m.mine || isOrganizer) && (
                <button type="button" onClick={() => void run("delete", () => deleteMemory(planId, m.id))}
                  className={`${link} shrink-0 text-sm`} aria-label={`Remove the message from ${m.by ?? "someone"}`}>Remove</button>
              )}
            </li>
          ))}
        </ul>
      )}

      {isOrganizer && (
        <div className="space-y-2 border-t border-rule pt-5">
          <button type="button" onClick={() => void onRecap()} disabled={making || items.length === 0} className={primary}>
            {making ? "Making the recap…" : hasRecap ? "Make it again with the latest" : "Make our recap"}
          </button>
          <p className="text-sm text-fog">
            {items.length === 0 ? "Add at least one photo or message first." : "It tells the story of the trip from everything above."}
          </p>
        </div>
      )}
    </section>
  );
}
