// Server-side helpers for calling the Jump backend (FastAPI, `uvicorn jump_api.main:app`).
// One endpoint serves all four engines: POST {JUMP_API_URL}/v1/run with { contract, payload }.

export const AGENTS = {
  synapse: { title: "Synapse" },
  ordinal: { title: "Ordinal" },
  atlas: { title: "Atlas" },
  nostalgia: { title: "Nostalgia" },
} as const;

export type AgentKey = keyof typeof AGENTS;

export function isAgentKey(k: string): k is AgentKey {
  return k in AGENTS;
}

export function apiBaseUrl(): string {
  return (process.env.JUMP_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
}

export type AgentResponse<T = unknown> = {
  request_id: string;
  contract: string;
  ok: boolean;
  payload: T;
  error?: string | null;
  is_mock: boolean;
  /** HTTP status the backend answered with (200 on success, 4xx for bad input, 5xx for engine errors). */
  status?: number;
};

/** Run one engine contract. Error answers from the backend come back as JSON (ok: false); network failures throw.
 * Pass the visitor's IP (see client-ip.ts) so the backend's rate limits count each visitor separately. */
export async function runContract<T = unknown>(
  contract: string,
  payload: unknown,
  { timeoutMs = 120_000, clientIp }: { timeoutMs?: number; clientIp?: string } = {},
): Promise<AgentResponse<T>> {
  const res = await fetch(`${apiBaseUrl()}/v1/run`, {
    method: "POST",
    headers: { "content-type": "application/json", ...(clientIp ? { "x-forwarded-for": clientIp } : {}) },
    body: JSON.stringify({ request_id: crypto.randomUUID(), contract, payload }),
    signal: AbortSignal.timeout(timeoutMs),
    cache: "no-store",
  });
  let body: AgentResponse<T>;
  try {
    body = (await res.json()) as AgentResponse<T>;
  } catch {
    throw new Error(`backend HTTP ${res.status} (not JSON)`);
  }
  return { ...body, status: res.status };
}
