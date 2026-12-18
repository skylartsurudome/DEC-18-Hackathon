// POST /api/agents/<synapse|ordinal|atlas|nostalgia>  body: { contract, payload }
// Server-side proxy so the browser never talks to agents directly (no CORS, no secrets).
import { callAgent, isAgentKey } from "@/lib/agents";

export async function POST(request: Request, { params }: { params: Promise<{ agent: string }> }) {
  const { agent } = await params;
  if (!isAgentKey(agent)) return Response.json({ error: `unknown agent ${agent}` }, { status: 404 });
  const body = (await request.json()) as { contract: string; payload: unknown };
  try {
    return Response.json(await callAgent(agent, body.contract, body.payload));
  } catch (err) {
    return Response.json({ ok: false, error: String(err) }, { status: 502 });
  }
}
