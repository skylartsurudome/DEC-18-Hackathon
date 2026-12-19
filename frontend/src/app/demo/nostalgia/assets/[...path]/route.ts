// Serves Nostalgia's own sample files (agents/nostalgia/fixtures: JSON + placeholder SVGs) to the story UI.
// Read-only, allow-listed extensions, no path traversal. Real user media never lives here.
import { readFile } from "node:fs/promises";
import path from "node:path";

const ROOT = path.resolve(process.cwd(), "..", "agents", "nostalgia", "fixtures");
const TYPES: Record<string, string> = {
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".mp4": "video/mp4",
};

export async function GET(_req: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const { path: parts } = await params;
  const file = path.resolve(ROOT, ...parts);
  const type = TYPES[path.extname(file).toLowerCase()];
  if (!file.startsWith(ROOT + path.sep) || !type) return new Response("not found", { status: 404 });
  try {
    const body = await readFile(file);
    return new Response(body, { headers: { "content-type": type, "cache-control": "public, max-age=300" } });
  } catch {
    return new Response("not found", { status: 404 });
  }
}
