"""Render recap slides as 1080x1920 PNG story cards with Pillow (no browser needed).

Raster media are cover-cropped into the card; vector placeholders become a gradient from their declared colors
with a visible SAMPLE badge. Text is wrapped to fit. Emoji are dropped (most system fonts can't draw them).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from ..ingest import resolve_uri
from ..models import NostalgiaRecap, NostalgiaSlide
from ..palette import hex_to_rgb

W, H = 1080, 1920
PAD = 84
FONT_BOLD = ["/System/Library/Fonts/Supplemental/Arial Black.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"]
FONT_REG = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/TTF/DejaVuSans.ttf"]
_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️]")


def _font(size: int, bold: bool = True):
    from PIL import ImageFont

    for p in (FONT_BOLD if bold else FONT_REG):
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _clean(text: Optional[str]) -> str:
    return _EMOJI.sub("", text or "").replace("  ", " ").strip()


def _wrap(draw, text: str, font, width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if draw.textlength(trial, font=font) <= width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def _text(draw, xy, text, font, fill, width, spacing=1.08, max_lines=8) -> int:
    x, y = xy
    lines = _wrap(draw, text, font, width)[:max_lines]
    size = getattr(font, "size", 40)
    for ln in lines:
        draw.text((x, y), ln, font=font, fill=fill)
        y += int(size * spacing)
    return y


def _fit_title(draw, text: str, width: int, max_size: int = 112, min_size: int = 56, max_lines: int = 5):
    size = max_size
    while size > min_size:
        f = _font(size)
        if len(_wrap(draw, text, f, width)) <= max_lines:
            return f
        size -= 6
    return _font(min_size)


def _media_image(recap: NostalgiaRecap, media_id: str):
    from PIL import Image

    m = next((x for x in recap.media if x.media_id == media_id), None)
    if not m:
        return None, None
    path, status = resolve_uri(m.uri)
    if status == "ok" and path and path.suffix.lower() not in (".svg",) and m.kind != "video":
        try:
            img = Image.open(path).convert("RGB")
            return img, m
        except Exception:
            pass
    # Placeholder / vector / video: gradient from the item's colors.
    cols = m.colors or ["#FF5A36", "#0B0B10"]
    c1, c2 = hex_to_rgb(cols[0]), hex_to_rgb(cols[1] if len(cols) > 1 else "#0B0B10")
    mid = tuple((a + b) // 2 for a, b in zip(c1, c2))
    seed = Image.new("RGB", (2, 2))
    seed.putdata([c1, mid, mid, c2])
    g = seed.resize((W, H), Image.Resampling.BILINEAR)
    return g, m


def _cover(img, w: int, h: int):
    from PIL import Image

    iw, ih = img.size
    scale = max(w / iw, h / ih)
    img = img.resize((int(iw * scale) + 1, int(ih * scale) + 1), Image.Resampling.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def render_slide(recap: NostalgiaRecap, slide: NostalgiaSlide, names: dict[str, str]):
    from PIL import Image, ImageDraw

    p = slide.palette
    bg, fg, accent = (p.background, p.foreground, p.accent) if p else ("#0B0B10", "#FFFFFF", "#FF5A36")
    card = Image.new("RGB", (W, H), bg)
    sample = False
    photo_h = 0
    if slide.media_ids and slide.kind not in ("highlight_reel",):
        img, m = _media_image(recap, slide.media_ids[0])
        if img is not None:
            photo_h = 1120 if slide.kind != "opening" else H
            card.paste(_cover(img, W, photo_h), (0, 0))
            sample = bool(m and m.is_demo_placeholder)
            # Fade photo into the background.
            fade = Image.new("L", (1, photo_h))
            for yy in range(photo_h):
                fade.putpixel((0, yy), int(255 * max(0.0, (yy - photo_h * 0.45) / (photo_h * 0.55))) if
                              slide.kind != "opening" else int(200 * max(0.0, (yy - photo_h * 0.3) / (photo_h * 0.7))))
            overlay = Image.new("RGB", (W, photo_h), bg)
            card.paste(overlay, (0, 0), fade.resize((W, photo_h)))
    elif slide.kind == "highlight_reel" and slide.media_ids:
        tiles = slide.media_ids[:6]
        tw, th = (W - PAD * 2 - 24) // 2, 330
        for i, mid in enumerate(tiles):
            img, m = _media_image(recap, mid)
            if img is None:
                continue
            x = PAD + (i % 2) * (tw + 24)
            y = 520 + (i // 2) * (th + 24)
            card.paste(_cover(img, tw, th), (x, y))
            sample = sample or bool(m and m.is_demo_placeholder)
    d = ImageDraw.Draw(card)
    width = W - PAD * 2
    y = max(PAD + 40, photo_h - 260) if slide.kind not in ("opening",) else 1180
    if slide.kind == "highlight_reel":
        y = PAD + 60
    if slide.kicker:
        d.text((PAD, y), _clean(slide.kicker).upper(), font=_font(34), fill=accent)
        y += 64
    title = _clean(slide.quote.text if slide.kind == "quote" and slide.quote else slide.title)
    if slide.kind == "quote":
        title = f"“{title}”"
    tf = _fit_title(d, title, width, 120 if slide.kind in ("quote", "opening") else 100)
    y = _text(d, (PAD, y), title, tf, fg, width, 1.04) + 24
    if slide.subtitle:
        y = _text(d, (PAD, y), _clean(slide.subtitle), _font(40, False), fg, width, 1.25, 3) + 18
    if slide.body and slide.kind not in ("next_adventure",):
        y = _text(d, (PAD, y), _clean(slide.body), _font(36, False), fg, width, 1.3, 4) + 18
    if slide.stats:
        sy = y + 20
        for i, st in enumerate(slide.stats[:6]):
            col, row = i % 2, i // 2
            x = PAD + col * (width // 2)
            yy = sy + row * 220
            d.text((x, yy), _clean(st.value), font=_font(96), fill=accent)
            _text(d, (x, yy + 108), _clean(st.label), _font(32, False), fg, width // 2 - 30, 1.15, 2)
        y = sy + ((len(slide.stats[:6]) + 1) // 2) * 220
    if slide.awards:
        for w in slide.awards[:7]:
            d.text((PAD, y), _clean(w.title), font=_font(40), fill=accent)
            y = _text(d, (PAD, y + 50), f"{names.get(w.recipient_id, w.recipient_id)}. {_clean(w.reason)}",
                      _font(30, False), fg, width, 1.25, 2) + 22
    if slide.rows:
        for r in slide.rows[:6]:
            mark = {"happened": "+", "changed": "~", "skipped": "x", "bonus": "*"}.get(r.status, "-")
            d.text((PAD, y), mark, font=_font(36), fill=accent)
            y = _text(d, (PAD + 50, y), _clean(f"{r.planned or 'Unplanned'} -> {r.actual}"), _font(30, False), fg,
                      width - 50, 1.22, 2) + 16
    if slide.caption and slide.kind not in ("quote",):
        _text(d, (PAD, H - 230), _clean(slide.caption), _font(32, False), fg, width, 1.2, 2)
    if slide.kind == "next_adventure":
        d.rounded_rectangle((PAD, H - 420, W - PAD, H - 280), radius=70, fill=fg)
        d.text((W // 2, H - 350), "Plan the next one", font=_font(48), fill=bg, anchor="mm")
    d.text((PAD, H - 110), "JUMP · NOSTALGIA", font=_font(26), fill=accent)
    if sample or recap.is_sample:
        label = "SAMPLE MEDIA" if sample else "SAMPLE DATA"
        f = _font(26)
        tw = int(d.textlength(label, font=f))
        d.rounded_rectangle((W - PAD - tw - 40, 60, W - PAD, 118), radius=29, fill="#000000")
        d.text((W - PAD - tw - 20, 74), label, font=f, fill="#FFFFFF")
    return card


def render_cards(recap: NostalgiaRecap, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    names = {p.user_id: p.name for p in recap.people}
    paths = []
    for s in recap.slides:
        img = render_slide(recap, s, names)
        path = out_dir / f"{s.order + 1:02d}_{s.kind}.png"
        img.save(path, format="PNG", optimize=True)
        paths.append(path)
    return paths
