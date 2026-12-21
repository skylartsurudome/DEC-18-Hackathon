// /api/v1/<path> -> ${JUMP_API_URL}/v1/<path>: the plan API, proxied so the browser never talks to the backend
// directly (no CORS; the backend stays private). Only plan routes, the interest list and signed photo links pass.
// Bodies stream through untouched (photo uploads); only the headers the backend needs are forwarded.
import { apiBaseUrl } from "@/lib/agents";
import { clientIp } from "@/lib/client-ip";

const ALLOWED = /^(interests|plans(\/[A-Za-z0-9_-]+(\/[A-Za-z0-9_.-]+){0,2})?|media\/[A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(jpg|png|webp))$/;
const REQUEST_HEADERS = ["content-type", "content-length", "x-jump-token"];
const RESPONSE_HEADERS = ["content-type", "content-disposition", "retry-after", "cache-control"];

type Ctx = { params: Promise<{ path: string[] }> };

async function forward(request: Request, { params }: Ctx): Promise<Response> {
  const { path } = await params;
  const sub = path.join("/");
  if (!ALLOWED.test(sub)) return Response.json({ ok: false, error: "Not found." }, { status: 404 });

  // The visitor's IP for the backend's rate limits, in a header of Jump's own: a platform proxy between the website
  // and the private API may rewrite X-Forwarded-For, but leaves this one alone.
  const ip = clientIp(request);
  const headers = new Headers({ "x-jump-client-ip": ip, "x-forwarded-for": ip });
  for (const h of REQUEST_HEADERS) {
    const v = request.headers.get(h);
    if (v) headers.set(h, v);
  }
  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  // Finding options runs three engines and the recap reads every photo: allow them time.
  const timeoutMs = sub.endsWith("/recap") ? 180_000 : sub.endsWith("/plan") ? 90_000 : 30_000;
  const init: RequestInit & { duplex?: "half" } = {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    duplex: hasBody ? "half" : undefined,
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(timeoutMs),
  };
  let upstream: Response;
  try {
    upstream = await fetch(`${apiBaseUrl()}/v1/${sub}${new URL(request.url).search}`, init);
  } catch {
    return Response.json({ ok: false, error: "Jump's server didn't answer. Try again in a moment." }, { status: 502 });
  }
  const out = new Headers();
  for (const h of RESPONSE_HEADERS) {
    const v = upstream.headers.get(h);
    if (v) out.set(h, v);
  }
  return new Response(upstream.status === 204 ? null : upstream.body, { status: upstream.status, headers: out });
}

export { forward as GET, forward as POST, forward as PUT, forward as PATCH, forward as DELETE };
