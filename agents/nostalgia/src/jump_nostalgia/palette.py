"""Dominant colors -> accessible slide palettes (WCAG contrast checked)."""

from __future__ import annotations

import colorsys
import re
from typing import Optional

from jump_shared.contracts import Palette

JUMP_ORANGE = "#FF5A36"
JUMP_INK = "#0B0B10"

# Original Jump fallbacks (dark base + signature orange), used when no image colors are available.
FALLBACKS = [
    Palette(background="#0B0B10", foreground="#FFFFFF", accent="#FF5A36", secondary="#FFB199"),
    Palette(background="#FF5A36", foreground="#0B0B10", accent="#FFFFFF", secondary="#FFD3C7"),
    Palette(background="#14123A", foreground="#FFFFFF", accent="#B8A9FF", secondary="#FF5A36"),
    Palette(background="#0F2A24", foreground="#F4FFF9", accent="#5EF2B5", secondary="#FF5A36"),
    Palette(background="#F6EFE6", foreground="#16120E", accent="#C2410C", secondary="#0B0B10"),
]


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{max(0, min(255, int(round(c)))):02X}" for c in rgb)


def luminance(h: str) -> float:
    def ch(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _hls(h: str) -> tuple[float, float, float]:
    r, g, b = hex_to_rgb(h)
    return colorsys.rgb_to_hls(r / 255, g / 255, b / 255)


def _from_hls(hh: float, ll: float, ss: float) -> str:
    r, g, b = colorsys.hls_to_rgb(hh, max(0, min(1, ll)), max(0, min(1, ss)))
    return rgb_to_hex((r * 255, g * 255, b * 255))


def svg_colors(svg_text: str) -> list[str]:
    """Colors an SVG declares (fill/stop-color), most frequent first. Used for placeholder art."""
    found = re.findall(r'(?:fill|stop-color)\s*=\s*"(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})"', svg_text)
    counts: dict[str, int] = {}
    for c in found:
        c = c.upper() if len(c) == 7 else rgb_to_hex(hex_to_rgb(c))
        counts[c] = counts.get(c, 0) + 1
    return [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])]


def image_colors(image, k: int = 5) -> list[str]:
    """Dominant colors via Pillow's median-cut quantizer (no numpy)."""
    small = image.convert("RGB").copy()
    small.thumbnail((96, 96))
    q = small.quantize(colors=k, method=0)
    pal = q.getpalette() or []
    counts = sorted(q.getcolors() or [], reverse=True)
    out = []
    for _, idx in counts:
        r, g, b = pal[idx * 3: idx * 3 + 3]
        out.append(rgb_to_hex((r, g, b)))
    return out


def _ensure_contrast(fg: str, bg: str, target: float) -> str:
    """Move ``fg`` lightness away from ``bg`` until the contrast target is met."""
    if contrast(fg, bg) >= target:
        return fg
    hh, ll, ss = _hls(fg)
    direction = 1 if luminance(bg) < 0.4 else -1
    for _ in range(40):
        ll += 0.025 * direction
        cand = _from_hls(hh, ll, ss)
        if contrast(cand, bg) >= target:
            return cand
    return "#FFFFFF" if direction > 0 else JUMP_INK


def palette_from_colors(colors: list[str], index: int = 0) -> Palette:
    """Build a slide palette from an image's dominant colors.

    Background: the dominant color pushed dark (keeps the photo's mood, makes type legible).
    Accent: the most saturated color, adjusted to >= 3:1 against the background.
    Foreground: white or ink, whichever passes 4.5:1 (it always does on our dark backgrounds).
    """
    if not colors:
        return FALLBACKS[index % len(FALLBACKS)]
    hh, ll, ss = _hls(colors[0])
    bg = _from_hls(hh, min(ll, 0.16), min(1.0, ss * 0.9 + 0.1))
    fg = "#FFFFFF" if contrast("#FFFFFF", bg) >= contrast(JUMP_INK, bg) else JUMP_INK
    if contrast(fg, bg) < 4.5:
        bg = _from_hls(hh, 0.1, ss)
    vivid = max(colors, key=lambda c: (_hls(c)[2] * (1 - abs(_hls(c)[1] - 0.5))))
    vh, vl, vs = _hls(vivid)
    accent = _ensure_contrast(_from_hls(vh, max(vl, 0.55), max(vs, 0.6)), bg, 3.0)
    secondary = _ensure_contrast(colors[1] if len(colors) > 1 else JUMP_ORANGE, bg, 3.0)
    return Palette(background=bg, foreground=fg, accent=accent, secondary=secondary)


def check(p: Palette) -> dict[str, float]:
    return {"fg_bg": round(contrast(p.foreground, p.background), 2),
            "accent_bg": round(contrast(p.accent, p.background), 2)}


def best_palette(colors: Optional[list[str]], index: int) -> Palette:
    p = palette_from_colors(colors or [], index)
    if contrast(p.foreground, p.background) < 4.5:
        return FALLBACKS[index % len(FALLBACKS)]
    return p
