// End-to-end check of a real group's plan in two browsers (uses the preinstalled `playwright` package).
//
//   node scripts/e2e_plan_flow.mjs --base=http://localhost:3100 [--shots=DIR]
//
// Needs the website (next start) and the backend running. The organizer starts a plan, answers and adds places; a
// friend joins from the link and answers; the organizer finds options and sends one; the friend taps "I'm in"; the
// calendar invite downloads; after the trip both add a photo and a message and the organizer makes the recap story;
// the privacy and terms pages exist. Checks that the friend's browser never receives the organizer's budget. With
// --shots, saves screenshots of the plan page at 390 px and 1280 px. Exit code 1 on any failure.
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.replace(/^--/, "").split("=")));
const base = (args.base || "http://localhost:3100").replace(/\/$/, "");
const shots = args.shots;
const ORGANIZER_BUDGET = "444.44";
// Protected Vercel previews: set VERCEL_AUTOMATION_BYPASS_SECRET (the project's Protection Bypass for Automation).
const bypass = process.env.VERCEL_AUTOMATION_BYPASS_SECRET;
const extraHTTPHeaders = bypass
  ? { "x-vercel-protection-bypass": bypass, "x-vercel-set-bypass-cookie": "true", "x-vercel-skip-toolbar": "1" }
  : undefined;

const failures = [];
const check = (ok, msg) => { if (ok) console.log(`ok   ${msg}`); else { failures.push(msg); console.log(`FAIL ${msg}`); } };
const day = (offset) => new Date(Date.now() + offset * 86_400_000).toISOString().slice(0, 10);

const browser = await chromium.launch();
const organizerCtx = await browser.newContext({ viewport: { width: 1280, height: 900 }, extraHTTPHeaders });
const friendCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, extraHTTPHeaders });
const ana = await organizerCtx.newPage();
const sam = await friendCtx.newPage();
const errors = [];
for (const [who, page] of [["organizer", ana], ["friend", sam]]) {
  page.on("pageerror", (e) => errors.push(`${who}: ${e}`));
  page.on("console", (m) => { if (m.type() === "error") errors.push(`${who}: ${m.text()}`); });
}
const friendBodies = [];
sam.on("response", async (r) => {
  if (!r.url().includes("/api/")) return;
  try { friendBodies.push(await r.text()); } catch { /* redirects and aborted requests have no body */ }
});

try {
  // 1. The organizer starts a plan, answers, and adds places.
  await ana.goto(`${base}/new`);
  await ana.getByLabel("Your name").fill("Ana");
  await ana.getByLabel("What's the plan?").fill("Big Sur weekend");
  await ana.getByLabel("From", { exact: true }).fill(day(20));
  await ana.getByLabel("To", { exact: true }).fill(day(50));
  await ana.getByRole("button", { name: "Create the plan" }).click();
  await ana.waitForURL(/\/p\/[A-Za-z0-9_-]{20,}$/, { timeout: 20_000 });
  const planUrl = ana.url();
  const planId = planUrl.split("/p/")[1];
  check(true, `plan created: ${planUrl}`);

  await ana.getByRole("button", { name: "hiking", exact: true }).click();
  await ana.getByLabel("The most you'd spend on this trip").fill(ORGANIZER_BUDGET);
  await ana.getByLabel("I can drive my car").check();
  await ana.getByLabel("Seats, including yours").selectOption("5");
  await ana.getByRole("button", { name: "Save my answers" }).click();
  await ana.getByRole("heading", { name: "Organizer tools" }).waitFor({ timeout: 15_000 });

  const places = [["Test Cabin", "200", "6", "3.5"], ["Valley Motel", "120", "4", "3"], ["Lake House", "320", "8", "4"]];
  for (const [name, price, sleeps, drive] of places) {
    const summary = ana.getByText("Add a place", { exact: true });
    if (!(await ana.getByLabel("Per night ($)").isVisible())) await summary.click();
    await ana.getByLabel("Name", { exact: true }).first().fill(name);
    await ana.getByLabel("Per night ($)").fill(price);
    await ana.getByLabel("Sleeps").fill(sleeps);
    await ana.getByLabel("Drive (hours)").fill(drive);
    if (name === "Lake House") { await ana.getByLabel("Hot tub").check(); await ana.getByLabel("Lake view").check(); }
    await ana.getByRole("button", { name: "Save the place" }).click();
    await ana.getByText(name, { exact: true }).waitFor({ timeout: 10_000 });
  }
  check(true, "organizer answered and added 3 places");

  // 2. A friend opens the link on a phone, joins and answers.
  await sam.goto(planUrl);
  await sam.getByLabel("Your name").fill("Sam");
  await sam.getByRole("button", { name: "Join the plan" }).click();
  await sam.getByLabel("The most you'd spend on this trip").waitFor({ timeout: 15_000 });
  await sam.getByRole("button", { name: "eating out", exact: true }).click();
  await sam.getByLabel("The most you'd spend on this trip").fill("333.33");
  await sam.getByRole("button", { name: "Save my answers" }).click();
  await sam.getByText("2 of 2 answered").waitFor({ timeout: 15_000 });
  check(true, "friend joined and answered");

  // 3. The organizer finds the options.
  await ana.reload();
  await ana.getByRole("button", { name: "Find our options" }).click();
  await ana.getByText(/trips simulated\. (One|Two|Three) made it\./).waitFor({ timeout: 60_000 });
  const tabs = await ana.getByRole("tab").count();
  check(tabs >= 1, `options appeared (${tabs})`);
  if (shots) {
    mkdirSync(shots, { recursive: true });
    await ana.screenshot({ path: `${shots}/plan-options-1280.png`, fullPage: true });
  }

  // 4. The organizer sends one to the group; the friend taps "I'm in"; the price re-splits; the invite downloads.
  await ana.getByRole("button", { name: "Send to the group chat" }).click();
  await ana.getByRole("button", { name: "I'm in" }).waitFor({ timeout: 15_000 });
  await sam.reload();
  const priceText = sam.locator("#event p[aria-live=polite]").first();
  await priceText.waitFor({ timeout: 15_000 });
  const before = (await priceText.textContent())?.trim();
  await sam.getByRole("button", { name: "I'm in" }).click();
  await sam.getByText(/^Sam is in\./).waitFor({ timeout: 15_000 });
  const after = (await priceText.textContent())?.trim();
  check(before !== after, `price re-split after "I'm in" (${before} -> ${after})`);
  if (shots) {
    await sam.screenshot({ path: `${shots}/plan-event-390.png`, fullPage: true });
    await ana.setViewportSize({ width: 390, height: 844 });
    await ana.screenshot({ path: `${shots}/plan-organizer-390.png`, fullPage: true });
  }

  const ics = await sam.evaluate(async (id) => {
    const auth = JSON.parse(localStorage.getItem(`jump:plan:${id}`) || "null");
    const r = await fetch(`/api/v1/plans/${id}/event.ics`, { headers: { "x-jump-token": auth.token } });
    return { status: r.status, type: r.headers.get("content-type"), body: await r.text() };
  }, planId);
  check(ics.status === 200 && ics.type?.startsWith("text/calendar") && ics.body.includes("BEGIN:VCALENDAR"),
    `calendar invite (${ics.status} ${ics.type})`);

  // 4b. The organizer adds another place after sending the trip: the old options are dropped, the trip card stays,
  // and the organizer can find options again.
  await ana.reload();
  if (!(await ana.getByLabel("Per night ($)").isVisible())) await ana.getByText("Add a place", { exact: true }).click();
  await ana.getByLabel("Name", { exact: true }).first().fill("Pine Lodge");
  await ana.getByLabel("Per night ($)").fill("180");
  await ana.getByLabel("Sleeps").fill("6");
  await ana.getByLabel("Drive (hours)").fill("3.5");
  await ana.getByRole("button", { name: "Save the place" }).click();
  await ana.getByRole("button", { name: "Find options again" }).click();
  await ana.locator("#options summary", { hasText: "Fresh options" }).waitFor({ timeout: 60_000 });
  check((await ana.getByRole("tab").count()) >= 1 && (await ana.locator("#event").count()) === 1,
    "organizer found options again after adding a place; the trip card stayed");

  // 5. After the trip: both add a photo and a favorite message; the organizer makes the recap story.
  await ana.setViewportSize({ width: 1280, height: 900 });
  await ana.getByRole("button", { name: "Our trip happened" }).click();
  const png = await ana.evaluate(() => {
    const c = Object.assign(document.createElement("canvas"), { width: 96, height: 64 });
    const g = c.getContext("2d");
    const grad = g.createLinearGradient(0, 0, 96, 64);
    grad.addColorStop(0, "#ff5a36");
    grad.addColorStop(1, "#14123a");
    g.fillStyle = grad;
    g.fillRect(0, 0, 96, 64);
    return c.toDataURL("image/png").split(",")[1];
  });
  const photo = (name) => ({ name, mimeType: "image/png", buffer: Buffer.from(png, "base64") });
  await ana.getByLabel("Add photos").setInputFiles(photo("cliffs.png"));
  await ana.getByAltText("Photo from Ana").waitFor({ timeout: 15_000 });
  await ana.getByLabel("A favorite message").fill("Sam: I'm never driving the cliff road again");
  await ana.getByRole("button", { name: "Add message" }).click();
  await ana.getByText("I'm never driving the cliff road again", { exact: false }).waitFor({ timeout: 15_000 });

  await sam.reload();   // memories exist now, so they're open for everyone
  await sam.getByLabel("Add photos").setInputFiles(photo("sunset.png"));
  await sam.getByAltText("Photo from Sam").waitFor({ timeout: 15_000 });
  await sam.getByLabel("A favorite message").fill("best dinner of my life");
  await sam.getByRole("button", { name: "Add message" }).click();
  await sam.getByText("best dinner of my life").waitFor({ timeout: 15_000 });
  check(true, "both added a photo and a message");

  await ana.reload();
  await ana.getByRole("button", { name: "Make our recap" }).click();
  const story = ana.getByRole("region", { name: /slide 1 of \d+/ });
  await story.waitFor({ timeout: 60_000 });
  const slides = Number((await story.getAttribute("aria-label")).match(/of (\d+)/)[1]);
  check(slides >= 3, `recap story has ${slides} slides`);
  if (shots) await ana.screenshot({ path: `${shots}/plan-recap-1280.png`, fullPage: true });

  // 6. Privacy and terms pages exist and the footer links to them.
  for (const path of ["/privacy", "/terms"]) {
    const res = await ana.goto(`${base}${path}`);
    check(res?.status() === 200, `${path} (${res?.status()})`);
  }
  await ana.goto(`${base}/`);
  const footer = ana.getByRole("navigation", { name: "Footer" });
  check(await footer.getByRole("link", { name: "Privacy" }).count() === 1 && await footer.getByRole("link", { name: "Terms" }).count() === 1,
    "footer links to privacy and terms");

  // 7. Privacy: nothing the friend's browser received contains the organizer's budget.
  check(friendBodies.length > 3 && !friendBodies.some((b) => b.includes(ORGANIZER_BUDGET)),
    `friend never received the organizer's budget (${friendBodies.length} responses checked)`);
  check(errors.length === 0, `no browser errors${errors.length ? `: ${errors.slice(0, 3).join(" | ")}` : ""}`);
} catch (err) {
  failures.push(String(err));
  console.log(`FAIL ${err}`);
  if (shots) {
    mkdirSync(shots, { recursive: true });
    await ana.screenshot({ path: `${shots}/failure-organizer.png`, fullPage: true }).catch(() => {});
    await sam.screenshot({ path: `${shots}/failure-friend.png`, fullPage: true }).catch(() => {});
  }
} finally {
  await browser.close();
}

console.log(failures.length ? `\n${failures.length} check(s) failed` : "\nplan flow: all checks passed");
process.exit(failures.length ? 1 : 0);
