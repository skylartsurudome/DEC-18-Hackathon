// POST /demo/atlas/api: the Atlas demo's server-side bridge to the backend (no CORS, no secrets in the browser).
//   { action: "plan", weights? }                       -> CompactRun (scores compacted for the scatterplot)
//   { action: "propose", plan, label }                 -> EventProposal
//   { action: "rsvp", event_id, user_id, status, proposal } -> EventProposal
//   { action: "confirm", event_id, proposal }          -> ConfirmedEvent (with .ics)
import { runContract } from "@/lib/agents";
import { clientIp } from "@/lib/client-ip";

type Score = { candidate_id: string; feasible: boolean; rejected_reason?: string | null; total: number; cost_per_person: number; satisfaction: number };
type Plan = { recommendations: { label: string; candidate: { candidate_id: string } }[]; simulation: { scores?: Score[] } & Record<string, unknown> } & Record<string, unknown>;

function compact(plan: Plan) {
  const { scores = [], ...sim } = plan.simulation;
  const reasons: string[] = [];
  const idx = new Map<string, number>();
  const pickIds = new Map(plan.recommendations.map((r) => [r.candidate.candidate_id, r.label]));
  const picks: Record<string, number> = {};
  const points = scores.map((s, i) => {
    const r = s.rejected_reason ?? "";
    if (r && !idx.has(r)) { idx.set(r, reasons.length); reasons.push(r); }
    const label = pickIds.get(s.candidate_id);
    if (label) picks[label] = i;
    return [Math.round((s.cost_per_person ?? 0) * 10) / 10, Math.round((s.satisfaction ?? 0) * 1000) / 1000,
      s.feasible ? 1 : 0, r ? idx.get(r)! : -1, Math.round((s.total ?? 0) * 1000) / 1000];
  });
  return { plan: { ...plan, simulation: sim }, points, reasons, picks, recorded: false };
}

export async function POST(request: Request) {
  const body = (await request.json()) as Record<string, unknown>;
  const opts = { clientIp: clientIp(request) };
  try {
    switch (body.action) {
      case "plan": {
        const res = await runContract<Plan>("AtlasDemo", { weights: body.weights ?? {} }, opts);
        if (!res.ok) return Response.json({ error: res.error }, { status: 502 });
        return Response.json(compact(res.payload));
      }
      case "propose": {
        const res = await runContract("EventProposal", { plan: body.plan, label: body.label }, opts);
        return Response.json(res.ok ? res.payload : { error: res.error }, { status: res.ok ? 200 : 502 });
      }
      case "rsvp": {
        const { event_id, user_id, status, proposal } = body;
        const res = await runContract("RSVP", { event_id, user_id, status, proposal }, opts);
        return Response.json(res.ok ? res.payload : { error: res.error }, { status: res.ok ? 200 : 502 });
      }
      case "confirm": {
        const res = await runContract("ConfirmedEvent", { event_id: body.event_id, proposal: body.proposal }, opts);
        return Response.json(res.ok ? res.payload : { error: res.error }, { status: res.ok ? 200 : 422 });
      }
      default:
        return Response.json({ error: "unknown action" }, { status: 400 });
    }
  } catch (err) {
    return Response.json({ error: `backend unreachable: ${String(err)}`, offline: true }, { status: 503 });
  }
}
