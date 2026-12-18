// Client-side 1080x1920 PNG card for one slide, drawn on a <canvas> from the slide data (no extra dependencies).
// Mirrors the Python exporter (agents/nostalgia/src/jump_nostalgia/export/cards.py).
import { PHOTO_SLIDES, artUrl, isPlaceholderMedia, mediaById, mediaUrl, nameOf, shownArt, slideUsesAiArt } from "./media";
import type { Recap, RecapSlide } from "./types";

const W = 1080;
const H = 1920;
const PAD = 84;

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function wrap(ctx: CanvasRenderingContext2D, text: string, width: number): string[] {
  const out: string[] = [];
  let cur = "";
  for (const w of text.split(/\s+/)) {
    const t = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(t).width <= width) cur = t;
    else {
      if (cur) out.push(cur);
      cur = w;
    }
  }
  if (cur) out.push(cur);
  return out;
}

function drawText(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, size: number, lh = 1.05, max = 7): number {
  const lines = wrap(ctx, text, W - PAD * 2).slice(0, max);
  for (const l of lines) {
    ctx.fillText(l, x, y);
    y += size * lh;
  }
  return y;
}

export async function slideToPng(recap: Recap, slide: RecapSlide): Promise<Blob | null> {
  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const p = slide.palette ?? { background: "#0B0B10", foreground: "#FFFFFF", accent: "#FF5A36" };
  const root = document.querySelector(".nst-root") ?? document.documentElement;
  const display = getComputedStyle(root).getPropertyValue("--nst-display").trim() || "system-ui";
  const serif = getComputedStyle(root).getPropertyValue("--nst-quote").trim() || "Georgia";
  ctx.fillStyle = p.background;
  ctx.fillRect(0, 0, W, H);

  const media = mediaById(recap)[slide.media_ids[0]];
  const art = shownArt(recap, slide);
  let textTop = 360;
  let sample = false;
  if (art && !PHOTO_SLIDES.has(slide.kind)) {
    // Text slides: AI art as a dimmed full-bleed backdrop (same treatment as the player).
    const img = await loadImage(artUrl(art)!);
    if (img) {
      const s = Math.max(W / img.width, H / img.height);
      ctx.drawImage(img, (W - img.width * s) / 2, (H - img.height * s) / 2, img.width * s, img.height * s);
      ctx.fillStyle = `${p.background}E0`;
      ctx.fillRect(0, 0, W, H);
    }
  }
  if (media || (art && PHOTO_SLIDES.has(slide.kind))) {
    const useArt = !!art && PHOTO_SLIDES.has(slide.kind) && (!media || isPlaceholderMedia(media));
    const url = useArt ? artUrl(art) : media ? mediaUrl(media.uri) : null;
    const img = url && !/\.(mp4|webm|mov)$/i.test(useArt ? url : media!.uri) ? await loadImage(url) : null;
    const ph = slide.kind === "opening" || slide.kind === "friendship" || slide.kind === "highlight_reel" ? H : 1100;
    if (img) {
      const s = Math.max(W / img.width, ph / img.height);
      ctx.drawImage(img, (W - img.width * s) / 2, (ph - img.height * s) / 2, img.width * s, img.height * s);
    } else {
      const g = ctx.createLinearGradient(0, 0, W, ph);
      g.addColorStop(0, media?.colors[0] ?? "#FF5A36");
      g.addColorStop(1, media?.colors[1] ?? "#14123A");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, ph);
    }
    const fade = ctx.createLinearGradient(0, ph * 0.35, 0, ph);
    fade.addColorStop(0, `${p.background}00`);
    fade.addColorStop(1, p.background);
    ctx.fillStyle = fade;
    ctx.fillRect(0, 0, W, ph);
    textTop = ph === H ? 1150 : 900;
    sample = !useArt && !!media?.is_demo_placeholder;
  }

  let y = textTop;
  ctx.textBaseline = "top";
  if (slide.kicker) {
    ctx.fillStyle = p.accent;
    ctx.font = `900 34px ${display}`;
    ctx.fillText(slide.kicker.toUpperCase(), PAD, y);
    y += 70;
  }
  const isQuote = slide.kind === "quote" && slide.quote;
  const title = isQuote ? `“${slide.quote!.text}”` : slide.title;
  const size = title.length > 60 ? 76 : title.length > 30 ? 92 : 110;
  ctx.fillStyle = p.foreground;
  ctx.font = isQuote ? `italic 400 ${size + 8}px ${serif}` : `900 ${size}px ${display}`;
  y = drawText(ctx, title, PAD, y, size) + 24;
  if (slide.subtitle) {
    ctx.font = `600 40px ${display}`;
    y = drawText(ctx, slide.subtitle, PAD, y, 40, 1.3, 3) + 20;
  }
  for (const st of slide.stats.slice(0, 6)) {
    ctx.fillStyle = p.accent === "#FFFFFF" ? p.foreground : p.accent;
    ctx.font = `900 88px ${display}`;
    ctx.fillText(st.value, PAD, y);
    ctx.fillStyle = p.foreground;
    ctx.font = `600 34px ${display}`;
    ctx.fillText(st.label, PAD + 20 + ctx.measureText(st.value).width + 40, y + 40);
    y += 120;
  }
  for (const a of slide.awards.slice(0, 7)) {
    ctx.fillStyle = p.accent;
    ctx.font = `900 40px ${display}`;
    ctx.fillText(`${a.title}: ${nameOf(recap, a.recipient_id)}`, PAD, y);
    y += 70;
  }
  for (const r of (slide.rows ?? []).slice(0, 6)) {
    ctx.fillStyle = p.foreground;
    ctx.font = `600 32px ${display}`;
    y = drawText(ctx, `${r.planned ?? "Unplanned"} → ${r.actual ?? ""}`, PAD, y, 32, 1.25, 2) + 14;
  }
  ctx.fillStyle = p.accent;
  ctx.font = `900 26px ${display}`;
  ctx.fillText("JUMP · NOSTALGIA", PAD, H - 110);
  if (sample || recap.is_sample) {
    const label = sample ? "SAMPLE MEDIA" : "SAMPLE DATA";
    ctx.font = `900 26px ${display}`;
    const tw = ctx.measureText(label).width;
    ctx.fillStyle = "#000000";
    ctx.beginPath();
    ctx.roundRect(W - PAD - tw - 40, 60, tw + 40, 58, 29);
    ctx.fill();
    ctx.fillStyle = "#FFFFFF";
    ctx.fillText(label, W - PAD - tw - 20, 76);
  }
  if (slideUsesAiArt(recap, slide)) {
    const label = "AI ART · RUNWARE";
    ctx.font = `900 26px ${display}`;
    const tw = ctx.measureText(label).width;
    ctx.fillStyle = "#000000";
    ctx.beginPath();
    ctx.roundRect(W - PAD - tw - 40, 132, tw + 40, 58, 29);
    ctx.fill();
    ctx.fillStyle = "#FFFFFF";
    ctx.fillText(label, W - PAD - tw - 20, 148);
  }
  return new Promise((resolve) => canvas.toBlob((b) => resolve(b), "image/png"));
}

export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
