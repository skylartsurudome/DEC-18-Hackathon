// Smoke check for the /demo pages in a real browser (uses the preinstalled `playwright` package).
//
//   node scripts/smoke_demo.mjs --base=http://localhost:3100 --expect=offline   # backend stopped
//   node scripts/smoke_demo.mjs --base=http://localhost:3100 --expect=live      # backend running
//
// Checks every demo returns 200, shows the right live/offline label, logs no unexpected console errors, that the
// old routes redirect to /demo, and that Nostalgia's sample assets are served. Exit code 1 on any failure.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.replace(/^--/, "").split("=")));
const base = (args.base || "http://localhost:3100").replace(/\/$/, "");
const expect = args.expect || "offline";
// Protected Vercel previews: set VERCEL_AUTOMATION_BYPASS_SECRET (the project's Protection Bypass for Automation).
const bypass = process.env.VERCEL_AUTOMATION_BYPASS_SECRET;
const extraHTTPHeaders = bypass
  ? { "x-vercel-protection-bypass": bypass, "x-vercel-set-bypass-cookie": "true", "x-vercel-skip-toolbar": "1" }
  : undefined;

const PAGES = [
  { path: "/demo/synapse", offline: "offline snapshot", live: "● live" },
  { path: "/demo/ordinal", offline: "recorded run", live: "Live engine" },
  { path: "/demo/atlas", offline: "Recorded run", live: "Live run" },
  { path: "/demo/nostalgia", offline: "cached engine output", live: "Live from the Nostalgia engine" },
];

const failures = [];
const fail = (msg) => { failures.push(msg); console.log(`FAIL ${msg}`); };

const browser = await chromium.launch();
for (const p of PAGES) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 }, extraHTTPHeaders });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    // With the backend stopped, the demos' API calls fail on purpose and the browser logs the failed load.
    if (expect === "offline" && /Failed to load resource/.test(m.text())) return;
    errors.push(m.text());
  });
  const res = await page.goto(base + p.path, { waitUntil: "networkidle" }).catch((e) => ({ status: () => String(e) }));
  if (res.status() !== 200) { fail(`${p.path}: HTTP ${res.status()}`); await page.close(); continue; }
  const want = expect === "live" ? p.live : p.offline;
  const avoid = expect === "live" ? p.offline : p.live;
  try {
    await page.getByText(want, { exact: false }).first().waitFor({ timeout: 30_000 });
  } catch {
    fail(`${p.path}: never showed "${want}"`);
  }
  if (await page.getByText(avoid, { exact: false }).count()) fail(`${p.path}: shows "${avoid}" while ${expect}`);
  if (errors.length) fail(`${p.path}: console errors: ${errors.slice(0, 3).join(" | ")}`);
  if (!failures.some((f) => f.startsWith(p.path))) console.log(`ok   ${p.path} (${expect})`);
  await page.close();
}
await browser.close();

for (const old of ["/synapse", "/ordinal", "/atlas", "/nostalgia"]) {
  const r = await fetch(base + old, { redirect: "manual", headers: extraHTTPHeaders });
  const loc = r.headers.get("location") || "";
  if (![301, 307, 308].includes(r.status) || !loc.endsWith(`/demo${old}`)) fail(`${old}: expected a redirect to /demo${old}, got ${r.status} ${loc}`);
  else console.log(`ok   ${old} -> ${loc}`);
}
const asset = await fetch(base + "/demo/nostalgia/assets/hackathon.sample.json", { headers: extraHTTPHeaders });
if (asset.status !== 200) fail(`/demo/nostalgia/assets/hackathon.sample.json: HTTP ${asset.status}`);
else console.log("ok   /demo/nostalgia/assets/hackathon.sample.json");

if (failures.length) { console.log(`\n${failures.length} failure(s)`); process.exit(1); }
console.log("\nall smoke checks passed");
