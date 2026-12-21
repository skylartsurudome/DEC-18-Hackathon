"use client";

// The organizer's tools: the places to compare (required), activities and rentals (optional), the gas price,
// removing a duplicate person, and deleting the plan. Every price here comes from the organizer.
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import {
  ApiError, addItem, deletePlan, forget, removeItem, updatePlan, type Interest, type ItemKind, type PlanView,
} from "@/lib/plan-client";
import { ErrorLine, input, link, secondary, usd } from "./ui";

const FEATURES: [string, string][] = [
  ["hot_tub", "Hot tub"], ["fireplace", "Fireplace"], ["lake_view", "Lake view"], ["lakefront", "Lakefront"],
  ["full_kitchen", "Full kitchen"], ["sauna", "Sauna"], ["pool", "Pool"], ["pet_friendly", "Pet friendly"],
  ["accessible", "Accessible"],
];
const featureName = Object.fromEntries(FEATURES);

type Props = { view: PlanView; interests: Interest[]; onChange: () => Promise<void> };

export default function OrganizerPanel({ view, interests, onChange }: Props) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const interestName = Object.fromEntries(interests.map((i) => [i.key, i.label]));

  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      await onChange();
      return true;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save. Check your connection and try again.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  const add = (kind: ItemKind) => async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const num = (k: string) => (String(f.get(k) ?? "").trim() === "" ? undefined : Number(f.get(k)));
    const txt = (k: string) => String(f.get(k) ?? "").trim() || undefined;
    const body: Record<string, unknown> =
      kind === "places" ? {
        name: txt("name"), url: txt("url"), price_per_night: num("price"), fees: num("fees") ?? 0, sleeps: num("sleeps"),
        drive_hours: num("drive"), distance_miles: num("miles"), features: f.getAll("features"),
      } : kind === "activities" ? {
        name: txt("name"), price_per_person: num("price") ?? 0, interest: txt("interest"), hours: num("hours") ?? 2,
        weather_sensitive: f.get("weather") === "on",
      } : { name: txt("name"), seats: num("seats"), price_per_day: num("price"), mpg: num("mpg") ?? null };
    for (const k of Object.keys(body)) if (body[k] === undefined) delete body[k];
    if (await act(() => addItem(view.id, kind, body))) form.reset();
  };

  const remove = (kind: ItemKind | "participants", itemId: string) => void act(() => removeItem(view.id, kind, itemId));

  return (
    <div className="space-y-12">
      <ErrorLine>{error}</ErrorLine>

      <Block title="Places to stay" hint="Paste the listing link and the price you see. Jump compares every place you add (up to 12).">
        <Items empty="No places yet. Add at least one to find options.">
          {(view.places ?? []).map((p) => (
            <Item key={p.id} onRemove={() => remove("places", p.id)} busy={busy} label={p.name}>
              <span className="font-semibold">{p.url ? <a href={p.url} target="_blank" rel="noopener noreferrer nofollow" className="underline-offset-4 hover:underline">{p.name}</a> : p.name}</span>
              <span className="text-fog"> {usd(p.price_per_night)} a night{p.fees ? ` plus ${usd(p.fees)} fees` : ""}, sleeps {p.sleeps}, {p.drive_hours} h away
                {p.features.length > 0 && `. ${p.features.map((f) => featureName[f] ?? f).join(", ")}`}</span>
            </Item>
          ))}
        </Items>
        <AddForm title="Add a place" submit="Save the place" onSubmit={add("places")} busy={busy}>
          <Labeled id="pl-name" label="Name"><input id="pl-name" name="name" required maxLength={120} placeholder="Cliff Cabin" className={input} /></Labeled>
          <Labeled id="pl-url" label="Link (optional)"><input id="pl-url" name="url" type="url" maxLength={500} placeholder="https://" className={input} /></Labeled>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Labeled id="pl-price" label="Per night ($)"><input id="pl-price" name="price" type="number" required min={1} max={20000} step="any" className={input} /></Labeled>
            <Labeled id="pl-fees" label="Fees, whole stay ($)"><input id="pl-fees" name="fees" type="number" min={0} max={20000} step="any" placeholder="0" className={input} /></Labeled>
            <Labeled id="pl-sleeps" label="Sleeps"><input id="pl-sleeps" name="sleeps" type="number" required min={1} max={50} className={input} /></Labeled>
            <Labeled id="pl-drive" label="Drive (hours)"><input id="pl-drive" name="drive" type="number" required min={0.1} max={24} step="any" className={input} /></Labeled>
          </div>
          <Labeled id="pl-miles" label="Distance in miles (optional, for gas)"><input id="pl-miles" name="miles" type="number" min={1} max={3000} step="any" className={`${input} max-w-48`} /></Labeled>
          <fieldset>
            <legend className="text-sm text-fog">Has</legend>
            <div className="mt-1 flex flex-wrap gap-x-4 gap-y-2">
              {FEATURES.map(([k, label]) => (
                <label key={k} className="flex items-center gap-2 text-sm"><input type="checkbox" name="features" value={k} className="size-4 accent-[#FF5A36]" />{label}</label>
              ))}
            </div>
          </fieldset>
        </AddForm>
      </Block>

      <Block title="Things to do (optional)" hint="Each one is matched to what people said they're into.">
        <Items empty="Nothing added yet.">
          {(view.activities ?? []).map((a) => (
            <Item key={a.id} onRemove={() => remove("activities", a.id)} busy={busy} label={a.name}>
              <span className="font-semibold">{a.name}</span>
              <span className="text-fog"> {a.price_per_person ? `${usd(a.price_per_person)} each` : "free"}, {a.hours} h, for {interestName[a.interest] ?? a.interest}{a.weather_sensitive ? ", weather permitting" : ""}</span>
            </Item>
          ))}
        </Items>
        <AddForm title="Add something to do" submit="Save it" onSubmit={add("activities")} busy={busy}>
          <Labeled id="ac-name" label="Name"><input id="ac-name" name="name" required maxLength={120} placeholder="Waterfall hike" className={input} /></Labeled>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Labeled id="ac-price" label="Per person ($)"><input id="ac-price" name="price" type="number" required min={0} max={5000} step="any" placeholder="0" className={input} /></Labeled>
            <Labeled id="ac-hours" label="Hours"><input id="ac-hours" name="hours" type="number" min={0.5} max={12} step="0.5" placeholder="2" className={input} /></Labeled>
            <Labeled id="ac-interest" label="For people into">
              <select id="ac-interest" name="interest" required className={input} defaultValue="">
                <option value="" disabled>Choose</option>
                {interests.map((i) => <option key={i.key} value={i.key}>{i.label}</option>)}
              </select>
            </Labeled>
          </div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" name="weather" className="size-4 accent-[#FF5A36]" />Depends on the weather</label>
        </AddForm>
      </Block>

      <Block title="Rental cars (optional)" hint="Friends' own cars come from their answers. Add a rental if you'll need one.">
        <Items empty="No rentals.">
          {(view.rentals ?? []).map((r) => (
            <Item key={r.id} onRemove={() => remove("rentals", r.id)} busy={busy} label={r.name}>
              <span className="font-semibold">{r.name}</span>
              <span className="text-fog"> {r.seats} seats, {usd(r.price_per_day)} a day{r.mpg ? `, ${r.mpg} mpg` : ""}</span>
            </Item>
          ))}
        </Items>
        <AddForm title="Add a rental" submit="Save the rental" onSubmit={add("rentals")} busy={busy}>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Labeled id="rn-name" label="Name"><input id="rn-name" name="name" required maxLength={120} placeholder="Minivan" className={input} /></Labeled>
            <Labeled id="rn-seats" label="Seats"><input id="rn-seats" name="seats" type="number" required min={2} max={15} className={input} /></Labeled>
            <Labeled id="rn-price" label="Per day ($)"><input id="rn-price" name="price" type="number" required min={1} max={2000} step="any" className={input} /></Labeled>
            <Labeled id="rn-mpg" label="MPG (optional)"><input id="rn-mpg" name="mpg" type="number" min={10} max={80} step="any" className={input} /></Labeled>
          </div>
        </AddForm>
      </Block>

      <GasPrice view={view} busy={busy} onSave={(v) => act(() => updatePlan(view.id, { gas_price: v }))} />

      {view.participants.length > 1 && (
        <Block title="People" hint="Joined twice from a new phone? Remove the extra one. Their answers go with them.">
          <ul className="divide-y divide-rule">
            {view.participants.filter((p) => p.role !== "organizer").map((p) => (
              <li key={p.id} className="flex items-center justify-between gap-3 py-2">
                <span>{p.name} <span className="text-fog">{p.answered ? "answered" : "hasn't answered"}</span></span>
                <button type="button" disabled={busy} className={`${link} text-sm`}
                  onClick={() => { if (window.confirm(`Remove ${p.name} from this plan?`)) remove("participants", p.id); }}>
                  Remove
                </button>
              </li>
            ))}
          </ul>
        </Block>
      )}

      <Block title="Delete this plan" hint="Deletes everything in it for everyone: answers, places, options and photos. This can't be undone.">
        <button type="button" disabled={busy} className={`${secondary} border-signal/60 text-signal`}
          onClick={() => {
            if (!window.confirm("Delete this plan for everyone? This can't be undone.")) return;
            void act(async () => { await deletePlan(view.id); forget(view.id); router.push("/"); });
          }}>
          Delete the plan
        </button>
      </Block>
    </div>
  );
}

function Block({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h3 className="text-lg font-bold">{title}</h3>
      {hint && <p className="max-w-[62ch] text-sm text-fog">{hint}</p>}
      {children}
    </section>
  );
}

function Items({ children, empty }: { children: ReactNode[]; empty: string }) {
  return children.length ? <ul className="divide-y divide-rule rounded-2xl bg-panel px-4 ring-1 ring-rule">{children}</ul>
    : <p className="text-sm text-fog">{empty}</p>;
}

function Item({ children, onRemove, busy, label }: { children: ReactNode; onRemove: () => void; busy: boolean; label: string }) {
  return (
    <li className="flex items-start justify-between gap-3 py-3 text-sm">
      <p>{children}</p>
      <button type="button" onClick={onRemove} disabled={busy} aria-label={`Remove ${label}`} className={`${link} shrink-0`}>Remove</button>
    </li>
  );
}

function AddForm({ title, submit, onSubmit, busy, children }: {
  title: string; submit: string; onSubmit: (e: React.FormEvent<HTMLFormElement>) => void; busy: boolean; children: ReactNode;
}) {
  return (
    <details className="rounded-2xl px-4 py-3 ring-1 ring-rule open:bg-panel/50">
      <summary className="cursor-pointer font-semibold text-lake focus-visible:outline-2 focus-visible:outline-paper">{title}</summary>
      <form onSubmit={onSubmit} className="mt-4 space-y-3">
        {children}
        <button type="submit" disabled={busy} className={secondary}>{busy ? "Saving…" : submit}</button>
      </form>
    </details>
  );
}

function Labeled({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return <div className="space-y-1"><label htmlFor={id} className="block text-sm text-fog">{label}</label>{children}</div>;
}

function GasPrice({ view, busy, onSave }: { view: PlanView; busy: boolean; onSave: (v: number | null) => Promise<boolean> }) {
  const [value, setValue] = useState(view.gas_price != null ? String(view.gas_price) : "");
  return (
    <Block title="Gas price (optional)" hint="Leave it empty and gas isn't counted. Jump never guesses a price.">
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); void onSave(value.trim() === "" ? null : Number(value)); }}>
        <div className="space-y-1">
          <label htmlFor="gas" className="block text-sm text-fog">Per gallon ($)</label>
          <input id="gas" type="number" min={1} max={15} step="0.01" value={value} onChange={(e) => setValue(e.target.value)} className={`${input} w-32!`} />
        </div>
        <button type="submit" disabled={busy} className={secondary}>Save gas price</button>
      </form>
    </Block>
  );
}
