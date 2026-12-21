// The visitor's IP, passed to the backend for its rate limits. On Vercel, x-real-ip and x-forwarded-for are set by
// the platform (a client-supplied x-forwarded-for is overwritten), so they are safe to pass on. Locally there is no
// proxy in front of `next start`, so these headers are whatever the client sent: fine for development only.
export function clientIp(request: Request): string {
  const real = request.headers.get("x-real-ip")?.trim();
  if (real) return real;
  const first = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
  return first || "127.0.0.1";
}
