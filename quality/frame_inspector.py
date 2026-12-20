#!/usr/bin/env python3
"""
Hidden Atlas — Automated Frame Inspector & Contact Sheet Generator
Extracts frames across every scene and transition boundary using FFmpeg,
checks for black frames, frozen scenes, and generates a contact sheet JPEG.
"""

from __future__ import annotations

import os
import json
import shutil
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG_BIN = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE_BIN = shutil.which("ffprobe") or "ffprobe"


def _probe_video(video_path: Path) -> dict:
    cmd = [
        FFPROBE_BIN, "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,codec_name,duration",
        "-of", "json",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {}
    try:
        data = json.loads(proc.stdout)
        streams = data.get("streams") or []
        if not streams:
            return {}
        s = streams[0]
        num, den = (s.get("r_frame_rate", "30/1").split("/") + ["1"])[:2]
        fps = round(float(num) / max(1.0, float(den)), 2)
        return {
            "width": int(s.get("width", 0)),
            "height": int(s.get("height", 0)),
            "fps": fps,
            "codec": s.get("codec_name", ""),
            "duration": float(s.get("duration", 0.0)),
        }
    except Exception:
        return {}


def _extract_frame(video_path: Path, timestamp: float, out_jpg: Path) -> Image.Image | None:
    cmd = [
        FFMPEG_BIN, "-y", "-nostats", "-loglevel", "error",
        "-ss", f"{max(0.0, timestamp):.2f}",
        "-i", str(video_path),
        "-frames:v", "1",
        "-q:v", "3",
        str(out_jpg),
    ]
    subprocess.run(cmd, capture_output=True)
    if out_jpg.exists() and out_jpg.stat().st_size > 1000:
        return Image.open(out_jpg).convert("RGB")
    return None


def inspect_video_frames(
    video_path: Path,
    schedule: list[dict],
    output_dir: Path,
    topic_id: str,
) -> dict:
    """Extracts representative frames per scene, detects defects, and writes a contact sheet."""
    probe = _probe_video(video_path)
    frames_dir = output_dir / f"{topic_id}_qa_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    black_scenes: list[str] = []
    frozen_scenes: list[str] = []
    scene_motion_scores: list[float] = []
    scene_histograms: list[np.ndarray] = []
    thumbs: list[tuple[str, Image.Image]] = []

    for idx, sc in enumerate(schedule):
        key = sc["scene_key"]
        dur = max(0.4, sc["end"] - sc["start"])
        t1 = sc["start"] + dur * 0.20
        t2 = sc["start"] + dur * 0.78

        im1 = _extract_frame(video_path, t1, frames_dir / f"{idx:02d}_{key}_a.jpg")
        im2 = _extract_frame(video_path, t2, frames_dir / f"{idx:02d}_{key}_b.jpg")
        if im1 is None or im2 is None:
            black_scenes.append(key)
            continue

        arr1 = np.asarray(im1.resize((270, 480)), dtype=np.float32)
        arr2 = np.asarray(im2.resize((270, 480)), dtype=np.float32)
        luma1 = float(np.mean(arr1))
        luma2 = float(np.mean(arr2))
        if luma1 < 8.0 or luma2 < 8.0:
            black_scenes.append(key)

        motion_diff = float(np.mean(np.abs(arr2 - arr1)))
        scene_motion_scores.append(motion_diff)
        if motion_diff < 0.6:
            frozen_scenes.append(key)

        hist, _ = np.histogram(arr1.flatten(), bins=32, range=(0, 256))
        hist = hist.astype(np.float32) / max(1.0, float(hist.sum()))
        scene_histograms.append(hist)
        thumbs.append((f"{sc['start']:.1f}s {key}", im1))

    duplicate_pairs: list[tuple[int, int]] = []
    for i in range(len(scene_histograms) - 1):
        sim = float(np.sum(np.minimum(scene_histograms[i], scene_histograms[i + 1])))
        if sim > 0.985:
            duplicate_pairs.append((i, i + 1))

    contact_sheet_path = output_dir / f"{topic_id}_contact_sheet.jpg"
    if thumbs:
        cols = min(3, len(thumbs))
        rows = (len(thumbs) + cols - 1) // cols
        tw, th = 360, 640
        sheet = Image.new("RGB", (cols * tw, rows * th), (16, 18, 24))
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default()
        for i, (lbl, im) in enumerate(thumbs):
            r, c = divmod(i, cols)
            resized = im.resize((tw, th), Image.Resampling.BILINEAR)
            sheet.paste(resized, (c * tw, r * th))
            draw.rectangle([c * tw + 8, r * th + 8, c * tw + tw - 8, r * th + 38], fill=(0, 0, 0))
            draw.text((c * tw + 16, r * th + 16), lbl, font=font, fill=(255, 230, 80))
        sheet.save(contact_sheet_path, "JPEG", quality=90)

    specs_ok = (
        probe.get("width", 0) >= 1080
        and probe.get("height", 0) >= 1920
        and probe.get("fps", 0) >= 29.0
    )

    return {
        "probe": probe,
        "specs_ok": specs_ok,
        "black_scenes": black_scenes,
        "frozen_scenes": frozen_scenes,
        "duplicate_adjacent_pairs": duplicate_pairs,
        "avg_interframe_motion": round(float(np.mean(scene_motion_scores)) if scene_motion_scores else 0.0, 2),
        "contact_sheet": str(contact_sheet_path) if contact_sheet_path.exists() else None,
    }
