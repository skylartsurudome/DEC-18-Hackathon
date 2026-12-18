// Server-side helpers for calling Jump agents over their REST endpoints.
// Agents run locally on 8101-8104 (bash scripts/run-demo.sh) or wherever JUMP_<AGENT>_URL points.

export const AGENTS = {
  synapse: { port: 8101, title: "Synapse" },
  ordinal: { port: 8102, title: "Ordinal" },
  atlas: { port: 8103, title: "Atlas" },
  nostalgia: { port: 8104, title: "Nostalgia" },
} as const;

export type AgentKey = keyof typeof AGENTS;

export function isAgentKey(k: string): k is AgentKey {
  return k in AGENTS;
}

export function agentBaseUrl(agent: AgentKey | "conductor"): string {
  const envKey = `JUMP_${agent.toUpperCase()}_URL`;
  const fromEnv = process.env[envKey];
  if (fromEnv) return fromEnv.replace(/\/$/, "");
  const port = agent === "conductor" ? 8100 : AGENTS[agent].port;
  return `http://127.0.0.1:${port}`;
}

export type AgentResponse<T = unknown> = {
  request_id: string;
  contract: string;
  ok: boolean;
  experience_id?: string | null;
  payload: T;
  error?: string | null;
  is_mock: boolean;
};

export async function callAgent<T = unknown>(
  agent: AgentKey,
  contract: string,
  payload: unknown,
  timeoutMs = 120_000,
): Promise<AgentResponse<T>> {
  const res = await fetch(`${agentBaseUrl(agent)}/${agent}/run`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ request_id: crypto.randomUUID(), contract, payload }),
    signal: AbortSignal.timeout(timeoutMs),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`${agent} HTTP ${res.status}`);
  return (await res.json()) as AgentResponse<T>;
}
