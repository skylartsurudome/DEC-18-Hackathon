// POST /api/agents/<synapse|ordinal|atlas|nostalgia>  body: { contract, payload }
// Server-side proxy so the browser never talks to the backend directly (no CORS, no secrets).
import { isAgentKey, runContract } from "@/lib/agents";
import { clientIp } from "@/lib/client-ip";

export async function POST(request: Request, { params }: { params: Promise<{ agent: string }> }) {
  const { agent } = await params;
  if (!isAgentKey(agent)) return Response.json({ ok: false, error: `unknown engine ${agent}` }, { status: 404 });
  const body = (await request.json()) as { contract: string; payload: unknown };
  try {
    const res = await runContract(body.contract, body.payload, { clientIp: clientIp(request) });
    return Response.json(res, { status: res.status ?? 200 });
  } catch (err) {
    return Response.json({ ok: false, error: `backend unreachable: ${String(err)}` }, { status: 502 });
  }
}
