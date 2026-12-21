// Browser client for the plan API (through the /api/v1 proxy). No accounts: joining a plan gives this device a
// private token, kept in localStorage under jump:plan:<id>. Only that token can change your answers or RSVP.
import type { Point, Ranked } from "@/components/atlas/types";

export type Interest = { key: string; label: string };
export type Person = { id: string; name: string; role: "organizer" | "member"; answered: boolean };
export type DateSpan = { start: string; end: string };
export type Me = {
  id: string; name: string; role: "organizer" | "member"; interests: Record<string, number>;
  budget_max: number | null; unavailable: DateSpan[]; car_seats: number | null;
  answered: boolean; suggested_interests: Record<string, number>;
};
export type Place = {
  id: string; name: string; url: string | null; price_per_night: number; fees: number; sleeps: number;
  bedrooms: number | null; drive_hours: number; distance_miles: number | null; features: string[];
};
export type Activity = { id: string; name: string; price_per_person: number; interest: string; hours: number; weather_sensitive: boolean };
export type Rental = { id: string; name: string; seats: number; price_per_day: number; mpg: number | null };
export type Options = {
  computed_at: string | null; recommendations: Ranked[];
  simulation: { generated: number; rejected: number; feasible: number; shortlisted: number;
    rejection_reasons: Record<string, number>; duration_ms: number; weights: Record<string, number> };
  points: Point[]; reasons: string[]; picks: Partial<Record<Ranked["label"], number>>; hidden_points: number;
  unanswered: string[]; left_out: Partial<Record<Ranked["label"], string[]>>; blocker: string | null; notes: string[];
  out_of_date: boolean; changed_since: string[];
};
export type RsvpStatus = "in" | "maybe" | "out" | "pending";
export type EventView = {
  event_id: string; title: string; location: string; start: string; end: string; status: "proposed" | "confirmed";
  committed_count: number; min_participants: number; price_per_person: number;
  rsvps: { participant_id: string; name: string; status: RsvpStatus }[]; option: Ranked; invited: boolean;
  my_share: number | null; my_share_items: Record<string, number>; trip_over: boolean;
};
export type PlanView = {
  id: string; title: string; idea: string; date_start: string; date_end: string;
  status: "collecting" | "planned" | "proposed" | "confirmed" | "done"; participants: Person[];
  // only for people in the plan:
  destination?: string | null; origin?: string | null; tz?: string; nights_min?: number; nights_max?: number;
  gas_price?: number | null; me?: Me; is_organizer?: boolean; places?: Place[]; activities?: Activity[];
  rentals?: Rental[]; options?: Options | null; event?: EventView | null; recap_ready?: boolean;
  memory_count?: number;
};
export type Memory = {
  id: string; kind: "photo" | "text"; text: string | null; url: string | null; by: string | null; mine: boolean;
  created_at: string;
};
export type Auth = { token: string; participantId: string };

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

const KEY = (id: string) => `jump:plan:${id}`;

export function getAuth(planId: string): Auth | null {
  try {
    const raw = localStorage.getItem(KEY(planId));
    return raw ? (JSON.parse(raw) as Auth) : null;
  } catch {
    return null;
  }
}

function setAuth(planId: string, auth: Auth) {
  try {
    localStorage.setItem(KEY(planId), JSON.stringify(auth));
  } catch {
    // private mode: the token lives for this page only
  }
}

export function forget(planId: string) {
  try {
    localStorage.removeItem(KEY(planId));
  } catch {}
}

async function api<T>(path: string, init: RequestInit & { planId?: string } = {}): Promise<T> {
  const { planId, ...rest } = init;
  const headers = new Headers(rest.headers);
  const auth = planId ? getAuth(planId) : null;
  if (auth) headers.set("x-jump-token", auth.token);
  if (rest.body && typeof rest.body === "string") headers.set("content-type", "application/json");
  const res = await fetch(`/api/v1/${path}`, { ...rest, headers, cache: "no-store" });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const wait = res.headers.get("retry-after");
    const msg = data?.error ?? `Something went wrong (HTTP ${res.status}).`;
    throw new ApiError(res.status === 429 && wait ? `${msg} (about ${Math.ceil(Number(wait) / 60)} min)` : msg, res.status);
  }
  return data as T;
}

const json = (body: unknown) => JSON.stringify(body);

export type NewPlan = {
  organizer_name: string; idea: string; date_start: string; date_end: string; nights_min: number; nights_max: number;
  tz: string; origin?: string; chat_text?: string;
};

export async function createPlan(input: NewPlan): Promise<string> {
  const out = await api<{ plan_id: string; participant_id: string; token: string }>("plans", { method: "POST", body: json(input) });
  setAuth(out.plan_id, { token: out.token, participantId: out.participant_id });
  return out.plan_id;
}

export const getPlan = (id: string) => api<PlanView>(`plans/${id}`, { planId: id });
export const interests = () => api<Interest[]>("interests");

export async function joinPlan(id: string, name: string) {
  const out = await api<{ participant_id: string; token: string }>(`plans/${id}/join`, { method: "POST", body: json({ name }) });
  setAuth(id, { token: out.token, participantId: out.participant_id });
}

export type Answers = {
  interests: Record<string, number>; budget_max: number; unavailable: DateSpan[];
  car_seats: number | null;
};
export const saveAnswers = (id: string, answers: Answers) => api<Me>(`plans/${id}/me`, { method: "PUT", body: json(answers), planId: id });
export const updatePlan = (id: string, patch: Record<string, unknown>) => api<PlanView>(`plans/${id}`, { method: "PATCH", body: json(patch), planId: id });

export type ItemKind = "places" | "activities" | "rentals";
export const addItem = (id: string, kind: ItemKind, body: Record<string, unknown>) =>
  api<Record<string, unknown>>(`plans/${id}/${kind}`, { method: "POST", body: json(body), planId: id });
export const removeItem = (id: string, kind: ItemKind | "participants", itemId: string) =>
  api<void>(`plans/${id}/${kind}/${itemId}`, { method: "DELETE", planId: id });

export const runPlanning = (id: string) => api<PlanView>(`plans/${id}/plan`, { method: "POST", planId: id });
export const choose = (id: string, label: Ranked["label"]) => api<EventView>(`plans/${id}/choose`, { method: "POST", body: json({ label }), planId: id });
export const rsvp = (id: string, status: Exclude<RsvpStatus, "pending">) =>
  api<EventView & { change: string }>(`plans/${id}/rsvp`, { method: "POST", body: json({ status }), planId: id });
export const deletePlan = (id: string) => api<void>(`plans/${id}`, { method: "DELETE", planId: id });

export const leavePlan = (id: string) => api<void>(`plans/${id}/me`, { method: "DELETE", planId: id });

export const listMemories = (id: string) => api<Memory[]>(`plans/${id}/memories`, { planId: id });
export const deleteMemory = (id: string, memoryId: string) =>
  api<void>(`plans/${id}/memories/${memoryId}`, { method: "DELETE", planId: id });
export const addMessage = (id: string, text: string) => {
  const form = new FormData();
  form.set("text", text);
  return api<{ id: string }>(`plans/${id}/memories`, { method: "POST", body: form, planId: id });
};

const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_PHOTO = 10 * 1024 * 1024;
const SAFE_UPLOAD = 4 * 1024 * 1024; // hosting platforms cap one request at about 4.5 MB

/** Check a photo and shrink big ones in the browser (the server still checks it and removes its location data).
 * A shrunk photo is re-encoded, so it loses its other metadata too, including the date it was taken. */
export async function preparePhoto(file: File): Promise<File> {
  if (!PHOTO_TYPES.includes(file.type)) throw new ApiError(`${file.name} isn't a JPEG, PNG or WebP photo.`, 422);
  if (file.size <= SAFE_UPLOAD) return file;
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    throw new ApiError(`${file.name} couldn't be read as a photo.`, 422);
  }
  const scale = Math.min(1, 2560 / Math.max(bitmap.width, bitmap.height));
  const canvas = Object.assign(document.createElement("canvas"), {
    width: Math.round(bitmap.width * scale), height: Math.round(bitmap.height * scale),
  });
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.86));
  if (!blob || blob.size > MAX_PHOTO) throw new ApiError(`${file.name} is too big to upload (10 MB at most).`, 413);
  return new File([blob], `${file.name.replace(/\.[^.]+$/, "")}.jpg`, { type: "image/jpeg" });
}

/** Signed photo links stop working after an hour. Calls `reload` every 30 minutes while the tab is visible, and as
 * soon as the tab comes back after being away that long. Returns the cleanup. */
export function refreshLinksEvery(reload: () => void, ms = 30 * 60_000): () => void {
  let last = Date.now();
  const go = () => { last = Date.now(); reload(); };
  const timer = setInterval(() => { if (document.visibilityState === "visible") go(); }, ms);
  const onVisible = () => { if (document.visibilityState === "visible" && Date.now() - last >= ms) go(); };
  document.addEventListener("visibilitychange", onVisible);
  return () => { clearInterval(timer); document.removeEventListener("visibilitychange", onVisible); };
}

export async function addPhoto(id: string, file: File) {
  const form = new FormData();
  form.set("file", await preparePhoto(file));
  return api<{ id: string }>(`plans/${id}/memories`, { method: "POST", body: form, planId: id });
}

export const makeRecap = (id: string) => api<Record<string, unknown>>(`plans/${id}/recap`, { method: "POST", planId: id });
export const getRecap = (id: string) => api<Record<string, unknown>>(`plans/${id}/recap`, { planId: id });

export const icsUrl = (id: string) => `/api/v1/plans/${id}/event.ics`;

/** The calendar invite needs this device's token, so it's fetched and saved rather than linked. */
export async function downloadIcs(id: string): Promise<void> {
  const auth = getAuth(id);
  const res = await fetch(icsUrl(id), { headers: auth ? { "x-jump-token": auth.token } : {}, cache: "no-store" });
  if (!res.ok) throw new ApiError((await res.json().catch(() => null))?.error ?? "No calendar invite yet.", res.status);
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: "jump-trip.ics" });   // the file name never carries the plan link
  a.click();
  URL.revokeObjectURL(url);
}
