// POST /api/demo -> runs the whole Tahoe pipeline through the Conductor agent (real uAgent messages).
import { agentBaseUrl } from "@/lib/agents";

export async function POST(request: Request) {
  const body = await request.text();
  try {
    const res = await fetch(`${agentBaseUrl("conductor")}/conductor/run`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: body || JSON.stringify({ scenario: "tahoe" }),
      signal: AbortSignal.timeout(180_000),
      cache: "no-store",
    });
    return Response.json(await res.json(), { status: res.status });
  } catch (err) {
    return Response.json({ ok: false, error: `conductor unreachable: ${String(err)}` }, { status: 502 });
  }
}
