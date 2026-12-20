#!/usr/bin/env python3
"""
Hidden Atlas — Procedural 3D & Scientific Visualization Engine (Zero-Cost CPU)
Generates authentic animated documentary scenes using NumPy + Pillow:
  1. cosmic_void_3d      : True 3D perspective star/galaxy filament fly-through
  2. pyramid_muon_cutaway: Animated 3D pyramid cross-section, cosmic muon rays & glowing hidden void
  3. geological_strata   : Animated subterranean/subglacial strata & flowing brine/magma chamber
  4. map_radar_pinpoint  : Animated satellite-grid target lock, sweeping radar & coordinate telemetry
  5. reference_layered   : Multi-plane depth parallax + drifting atmospheric dust/particles over real photos
"""

from __future__ import annotations

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _make_stars(seed: int = 42, count: int = 380):
    rng = np.random.default_rng(seed)
    # Place stars in 3D space, carving an eerie low-density void near center when needed
    x = rng.uniform(-1.6, 1.6, count)
    y = rng.uniform(-2.4, 2.4, count)
    z = rng.uniform(0.15, 2.8, count)
    sizes = rng.uniform(1.2, 4.2, count)
    colors = rng.choice([0, 1, 2], size=count, p=[0.65, 0.25, 0.10])
    return x, y, z, sizes, colors


_STAR_CACHE = _make_stars(42, 420)
_DUST_RNG = np.random.default_rng(108)
_DUST_X = _DUST_RNG.uniform(0.0, 1.0, 55)
_DUST_Y = _DUST_RNG.uniform(0.0, 1.0, 55)
_DUST_VX = _DUST_RNG.uniform(-0.015, 0.025, 55)
_DUST_VY = _DUST_RNG.uniform(-0.04, -0.01, 55)
_DUST_R = _DUST_RNG.uniform(1.5, 4.5, 55)
_BG_CACHE: dict[tuple[int, int, int, float], Image.Image] = {}
_HUD_FONT = None


def _get_dimmed_bg(base_img: Image.Image, width: int, height: int, factor: float) -> Image.Image:
    key = (id(base_img), width, height, factor)
    cached = _BG_CACHE.get(key)
    if cached is not None:
        return cached.copy()
    bg = base_img.resize((width, height), Image.Resampling.BILINEAR)
    arr = (np.asarray(bg, dtype=np.float32) * factor).astype(np.uint8)
    res = Image.fromarray(arr, mode="RGB")
    if len(_BG_CACHE) > 24:
        _BG_CACHE.clear()
    _BG_CACHE[key] = res
    return res.copy()


def _get_hud_font():
    global _HUD_FONT
    if _HUD_FONT is not None:
        return _HUD_FONT
    import os
    for p in ("C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(p):
            try:
                _HUD_FONT = ImageFont.truetype(p, 24)
                return _HUD_FONT
            except Exception:
                pass
    _HUD_FONT = ImageFont.load_default()
    return _HUD_FONT


def render_cosmic_void_3d(
    base_img: Image.Image | None,
    t_rel: float,
    dur: float,
    width: int = 1080,
    height: int = 1920,
    label: str = "DEEP SPACE • 330M LIGHT-YEARS",
) -> Image.Image:
    """Renders a true 3D perspective star & filament fly-through around a dark central void."""
    progress = max(0.0, min(1.0, t_rel / max(0.1, dur)))
    # Subtle deep-space vertical gradient + faint background nebula tint from reference image if available
    if base_img is not None:
        frame = _get_dimmed_bg(base_img, width, height, 0.32)
    else:
        yy = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
        arr = np.zeros((height, width, 3), dtype=np.uint8)
        arr[:, :, 0] = (5 + 10 * np.sin(yy * math.pi)).astype(np.uint8)
        arr[:, :, 1] = (8 + 14 * np.sin(yy * math.pi)).astype(np.uint8)
        arr[:, :, 2] = (18 + 26 * np.sin(yy * math.pi)).astype(np.uint8)
        frame = Image.fromarray(arr, mode="RGB")

    draw = ImageDraw.Draw(frame, "RGBA")

    cx, cy = width // 2, int(height * 0.43)
    # Dark void sphere in center
    void_r = int(210 + 45 * math.sin(progress * math.pi))
    for step in range(6, 0, -1):
        rr = int(void_r * (1.0 + step * 0.10))
        alpha = int(24 * (7 - step))
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(4, 5, 12, alpha))
    draw.ellipse([cx - void_r, cy - void_r, cx + void_r, cy + void_r], fill=(2, 3, 7, 235), outline=(90, 150, 255, 130), width=3)

    # 3D perspective projection of stars moving toward viewer
    sx, sy, sz, ss, sc = _STAR_CACHE
    z_anim = ((sz - t_rel * 0.35) % 2.65) + 0.15
    px = cx + (sx / z_anim) * (width * 0.48)
    py = cy + (sy / z_anim) * (width * 0.48)

    palette = [(235, 244, 255), (255, 224, 150), (140, 200, 255)]
    for i in range(len(px)):
        ix, iy = int(px[i]), int(py[i])
        if not (0 <= ix < width and 0 <= iy < height):
            continue
        # Keep interior of the Bootes Void sparse
        dist = math.hypot(ix - cx, iy - cy)
        if dist < void_r * 0.85 and i % 9 != 0:
            continue
        zi = float(z_anim[i])
        rad = max(1, int(float(ss[i]) * (1.8 / zi)))
        rad = min(rad, 8)
        alpha = min(255, max(50, int(255 * (1.0 - zi / 2.8))))
        c = palette[int(sc[i])]
        draw.ellipse([ix - rad, iy - rad, ix + rad, iy + rad], fill=(c[0], c[1], c[2], alpha))

    # Subtle scientific telemetry ring & label
    ring_r = void_r + 24
    draw.arc([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r], start=int(t_rel * 40), end=int(t_rel * 40 + 110), fill=(255, 215, 70, 180), width=3)
    draw.arc([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r], start=int(t_rel * 40 + 180), end=int(t_rel * 40 + 270), fill=(110, 195, 255, 160), width=3)

    _draw_hud_tag(draw, width, label)
    return frame


def render_pyramid_muon_cutaway(
    base_img: Image.Image | None,
    t_rel: float,
    dur: float,
    width: int = 1080,
    height: int = 1920,
    label: str = "MUON TOMOGRAPHY • HIDDEN VOID",
) -> Image.Image:
    """Renders an animated Great Pyramid cross-section with penetrating muon rays & glowing void."""
    progress = max(0.0, min(1.0, t_rel / max(0.1, dur)))
    if base_img is not None:
        frame = _get_dimmed_bg(base_img, width, height, 0.42)
    else:
        frame = Image.new("RGB", (width, height), (14, 16, 26))

    draw = ImageDraw.Draw(frame, "RGBA")

    # Pyramid geometry (front cutaway + 3D side facet)
    apex = (width // 2, 420)
    base_left = (110, 1340)
    base_right = (890, 1340)
    side_far = (1010, 1260)

    # Shaded stone pyramid body
    draw.polygon([apex, base_left, base_right], fill=(54, 46, 38, 220), outline=(215, 180, 115, 210))
    draw.polygon([apex, base_right, side_far], fill=(34, 29, 25, 225), outline=(170, 140, 90, 180))

    # Limestone horizontal strata lines
    for frac in np.linspace(0.15, 0.92, 12):
        y = int(apex[1] + (base_left[1] - apex[1]) * frac)
        x_l = int(apex[0] + (base_left[0] - apex[0]) * frac)
        x_r = int(apex[0] + (base_right[0] - apex[0]) * frac)
        draw.line([(x_l, y), (x_r, y)], fill=(120, 102, 78, 85), width=2)

    # Known passages (Descending + Grand Gallery + King's Chamber)
    draw.line([(360, 820), (520, 980), (585, 980)], fill=(130, 165, 210, 180), width=12)
    draw.rectangle([570, 955, 640, 1005], fill=(95, 130, 180, 175), outline=(175, 210, 255, 220), width=2)

    # Mysterious Big Void pulsing above the Grand Gallery
    pulse = 0.6 + 0.4 * math.sin(t_rel * 5.0)
    void_poly = [(425, 765), (660, 765), (680, 820), (445, 820)]
    glow_alpha = int(120 + 110 * pulse)
    draw.polygon(void_poly, fill=(255, 200, 45, glow_alpha), outline=(255, 235, 130, 255))

    # Animated cosmic muon rays descending through stone toward sensors
    for i in range(9):
        rx_top = 220 + i * 78
        ray_phase = (t_rel * 1.6 + i * 0.19) % 1.0
        y_start = int(140 + ray_phase * 520)
        y_end = y_start + 360
        draw.line([(rx_top, y_start), (rx_top + 22, y_end)], fill=(90, 225, 255, 170), width=4)
        draw.ellipse([rx_top + 16, y_end - 6, rx_top + 28, y_end + 6], fill=(180, 250, 255, 230))

    # Horizontal scan beam sweeping across the void
    scan_y = int(520 + 520 * (0.5 + 0.5 * math.sin(progress * math.pi * 2)))
    draw.line([(170, scan_y), (850, scan_y)], fill=(70, 240, 255, 160), width=3)

    _draw_hud_tag(draw, width, label)
    return frame


def render_geological_strata(
    base_img: Image.Image | None,
    t_rel: float,
    dur: float,
    width: int = 1080,
    height: int = 1920,
    label: str = "SUBSURFACE CROSS-SECTION",
) -> Image.Image:
    """Renders an animated subterranean/subglacial cutaway with flowing fluid chamber."""
    progress = max(0.0, min(1.0, t_rel / max(0.1, dur)))
    if base_img is not None:
        frame = _get_dimmed_bg(base_img, width, height, 0.52)
    else:
        frame = Image.new("RGB", (width, height), (14, 22, 34))

    draw = ImageDraw.Draw(frame, "RGBA")

    # Top surface horizon + glacial/rock strata layers
    strata = [
        (560, (195, 220, 242, 165)),
        (760, (110, 145, 180, 185)),
        (980, (55, 75, 102, 205)),
        (1240, (28, 36, 52, 225)),
    ]
    for idx, (y0, col) in enumerate(strata):
        y1 = strata[idx + 1][0] if idx + 1 < len(strata) else 1560
        pts = [(0, y0)]
        for x in range(0, width + 120, 120):
            pts.append((x, y0 + int(16 * math.sin(x * 0.01 + idx + progress * 2))))
        pts.extend([(width, y1), (0, y1)])
        draw.polygon(pts, fill=col)

    # Hidden pressurized subterranean/subglacial chamber pulsing
    pulse = 0.55 + 0.45 * math.sin(t_rel * 4.5)
    ch_box = [220, 1080, 860, 1340]
    draw.ellipse(ch_box, fill=(175, 26, 36, int(150 + 80 * pulse)), outline=(255, 120, 110, 230), width=4)

    # Rising seepage fracture leading toward surface
    for k in range(5):
        frac = ((t_rel * 0.7 + k * 0.2) % 1.0)
        py = int(1120 - frac * 540)
        px = int(520 + 28 * math.sin(frac * 8 + k))
        draw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(235, 55, 65, 210))
    draw.line([(520, 1120), (505, 860), (535, 680), (510, 560)], fill=(220, 40, 52, 190), width=10)

    # Depth ruler on right edge
    for d_idx, y_tick in enumerate(range(600, 1450, 200)):
        draw.line([(940, y_tick), (995, y_tick)], fill=(255, 220, 90, 190), width=3)

    _draw_hud_tag(draw, width, label)
    return frame


def render_map_radar_pinpoint(
    base_img: Image.Image | None,
    t_rel: float,
    dur: float,
    width: int = 1080,
    height: int = 1920,
    label: str = "LOCATION SCAN • FIELD SITE",
) -> Image.Image:
    """Renders an animated reconnaissance grid & radar pulse over the authentic site image."""
    if base_img is not None:
        zoom = 1.04 + 0.14 * max(0.0, min(1.0, t_rel / max(0.1, dur)))
        nw, nh = int(width * zoom), int(height * zoom)
        scaled = base_img.resize((nw, nh), Image.Resampling.BILINEAR)
        cx0, cy0 = (nw - width) // 2, (nh - height) // 2
        frame = scaled.crop((cx0, cy0, cx0 + width, cy0 + height)).convert("RGB")
    else:
        frame = Image.new("RGB", (width, height), (14, 24, 28))

    draw = ImageDraw.Draw(frame, "RGBA")
    # Subtle coordinate grid lines
    for x in range(120, width, 180):
        draw.line([(x, 220), (x, height - 220)], fill=(120, 220, 255, 38), width=1)
    for y in range(280, height - 220, 180):
        draw.line([(60, y), (width - 60, y)], fill=(120, 220, 255, 38), width=1)

    cx, cy = width // 2, int(height * 0.44)
    for r_i in range(3):
        phase = (t_rel * 0.8 + r_i * 0.33) % 1.0
        rr = int(40 + phase * 240)
        alpha = int(200 * (1.0 - phase))
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 220, 75, alpha), width=3)

    draw.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=(255, 220, 75, 235))
    _draw_hud_tag(draw, width, label)
    return frame


def render_layered_reference_frame(
    base_frame: Image.Image,
    t_rel: float,
    width: int = 1080,
    height: int = 1920,
    reference_label: str = "",
) -> Image.Image:
    """
    Enhances an authentic reference frame with drifting atmospheric dust motes
    and subtle documentary framing (never just a flat zoom).
    """
    frame = base_frame.convert("RGB")
    draw = ImageDraw.Draw(frame, "RGBA")

    # Independent drifting atmospheric particles
    px = ((_DUST_X + _DUST_VX * t_rel) % 1.0) * width
    py = ((_DUST_Y + _DUST_VY * t_rel) % 1.0) * height
    for i in range(len(px)):
        ix, iy = int(px[i]), int(py[i])
        r = int(_DUST_R[i])
        alpha = int(65 + 45 * math.sin(t_rel * 2.5 + i))
        draw.ellipse([ix - r, iy - r, ix + r, iy + r], fill=(255, 235, 185, max(20, alpha)))

    if reference_label:
        _draw_hud_tag(draw, width, reference_label)
    return frame


def _draw_hud_tag(draw: ImageDraw.ImageDraw, width: int, text: str):
    if not text:
        return
    clean = text[:42].upper()
    font = _get_hud_font()
    bbox = draw.textbbox((0, 0), clean, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 20, 10
    bx = (width - (tw + pad_x * 2)) // 2
    by = 155
    draw.rounded_rectangle(
        [(bx, by), (bx + tw + pad_x * 2, by + th + pad_y * 2)],
        radius=12,
        fill=(10, 14, 22, 175),
        outline=(255, 215, 75, 190),
        width=2,
    )
    draw.text((bx + pad_x, by + pad_y - 2), clean, font=font, fill=(255, 230, 120, 245))
