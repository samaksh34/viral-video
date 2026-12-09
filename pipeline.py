#!/usr/bin/env python3
"""
Hidden Atlas — Automated Multi-Scene YouTube Shorts Generator
- High-frequency visual pacing (cuts every 2-5 seconds)
- Dynamic Ken Burns & cinematic camera motion (Push, Pull, Whip Pan, Punch Zoom, Shake)
- Center-screen kinetic word-by-word typography with golden highlights & drop shadows
- Adaptive documentary/mystery background music ducked under fast-paced narration
- Cross-platform support (Windows, macOS, Linux / GitHub Actions)
"""

import os
import sys
import json
import math
import shutil
import asyncio
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
OUTPUT_DIR = BASE_DIR / "output"
FINAL_DIR = BASE_DIR / "final"
CONFIG_FILE = BASE_DIR / "channel_config.json"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
FINAL_DIR.mkdir(parents=True, exist_ok=True)


def load_channel_config() -> dict:
    defaults = {
        "channel_name": "Hidden Atlas",
        "channel_tagline": "Explore Beyond the Obvious.",
        "voice": "en-US-AndrewMultilingualNeural",
        "voice_rate": "+10%",
        "show_avatar_bubble": False,
        "default_music_track": "comfortable_mystery_2.mp3",
        "category_music_map": {},
        "music_volume": 0.11,
    }
    if CONFIG_FILE.exists():
        try:
            loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            defaults.update(loaded)
        except Exception:
            pass
    return defaults


CHANNEL_CONFIG = load_channel_config()

FFMPEG_BIN = shutil.which("ffmpeg") or (
    "/opt/homebrew/bin/ffmpeg" if os.path.exists("/opt/homebrew/bin/ffmpeg") else "ffmpeg"
)


def _pick_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


FONT_PATH = _pick_font([
    "C:/Windows/Fonts/impact.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Impact.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])

FONT_BADGE = _pick_font([
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]) or FONT_PATH

SCENE_ASSETS = {}

TOPIC = {
    "id": "hidden_atlas_sample",
    "category": "lost_civilizations",
    "title": "The Lost Egyptian City Found Underwater 🌊 #shorts",
    "hook": "For twelve hundred years, historians thought the ancient city of Heracleion was just a myth.",
    "keywords": {"TWELVE", "HUNDRED", "MYTH", "OCEAN", "TEMPLES", "STATUES", "GOLD", "SANK", "HIDDEN"},
    "tags": ["#shorts", "#HiddenAtlas", "#history", "#mystery", "#lostcivilization"],
}


def _load_font(path: str | None, size: int):
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _create_atmospheric_fallback(width: int = 1080, height: int = 1920) -> Image.Image:
    """Creates a dark atmospheric documentary backdrop when an asset is unavailable."""
    img = Image.new("RGB", (width, height), (10, 14, 24))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        ratio = y / max(1, height - 1)
        r = int(8 + 18 * math.sin(ratio * math.pi))
        g = int(12 + 22 * math.sin(ratio * math.pi))
        b = int(22 + 34 * math.sin(ratio * math.pi))
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    return img


async def generate_voiceover(script_segments, out_audio_path, voice: str | None = None, rate: str | None = None):
    import time
    full_text = " ".join([seg[0] for seg in script_segments])
    temp_vtt = out_audio_path.with_suffix(".vtt")

    primary_voice = voice or CHANNEL_CONFIG.get("voice", "en-US-AndrewMultilingualNeural")
    tts_rate = rate or CHANNEL_CONFIG.get("voice_rate", "+12%")
    candidate_voices = [primary_voice]
    for fallback_v in ("en-US-ChristopherNeural", "en-US-GuyNeural", "en-US-EricNeural"):
        if fallback_v not in candidate_voices:
            candidate_voices.append(fallback_v)

    last_err = ""
    succeeded = False
    for v_idx, tts_voice in enumerate(candidate_voices):
        for attempt in range(2):
            if v_idx > 0 or attempt > 0:
                time.sleep(1.5)
            cmd = [
                sys.executable, "-m", "edge_tts",
                "--text", full_text,
                "--voice", tts_voice,
                "--rate", tts_rate,
                "--write-media", str(out_audio_path),
                "--write-subtitles", str(temp_vtt),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and out_audio_path.exists() and out_audio_path.stat().st_size > 1000:
                if v_idx > 0:
                    print(f"Voiceover succeeded using fallback voice '{tts_voice}'.")
                succeeded = True
                break
            last_err = proc.stderr or proc.stdout
            print(f"edge-tts attempt failed ({tts_voice}, try {attempt + 1}): {last_err.splitlines()[-1] if last_err else 'unknown error'}")
        if succeeded:
            break

    if not succeeded:
        raise RuntimeError(f"edge-tts failed across all fallback voices: {last_err}")

    probe = subprocess.run([FFMPEG_BIN, "-i", str(out_audio_path)], capture_output=True, text=True)
    duration = 32.0
    for line in probe.stderr.splitlines():
        if "Duration:" in line:
            parts = line.split("Duration:")[1].split(",")[0].strip().split(":")
            duration = float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            break

    timed_subs = []
    if temp_vtt.exists():
        blocks = temp_vtt.read_text(encoding="utf-8").strip().split("\n\n")
        for b in blocks:
            lines = [l.strip() for l in b.splitlines() if l.strip()]
            time_line, text_lines = None, []
            for l in lines:
                if "-->" in l:
                    time_line = l
                elif time_line and not l.isdigit():
                    text_lines.append(l)
            if time_line and text_lines:
                start_str, end_str = [x.strip() for x in time_line.split("-->")]

                def p_time(s):
                    s = s.replace(",", ".")
                    p = s.split(":")
                    if len(p) == 3:
                        return float(p[0]) * 3600 + float(p[1]) * 60 + float(p[2])
                    return float(p[0]) * 60 + float(p[1])

                timed_subs.append((p_time(start_str), p_time(end_str), " ".join(text_lines)))

    return duration, timed_subs


def build_kinetic_word_schedule(timed_subs, keywords_set):
    """
    Transforms sentence subtitles into rapid 2-3 word kinetic chunks
    with exact active-word timing for mobile Shorts center viewing.
    """
    chunks = []
    for s_start, s_end, sentence in timed_subs:
        words = sentence.upper().split()
        if not words:
            continue
        total_dur = max(0.2, s_end - s_start)
        per_word_dur = total_dur / len(words)

        i = 0
        while i < len(words):
            group_size = 2
            if len(words) - i == 3:
                group_size = 3
            group = words[i:i + group_size]
            c_start = s_start + i * per_word_dur
            c_end = s_start + (i + len(group)) * per_word_dur

            word_timings = []
            for j, w in enumerate(group):
                w_start = s_start + (i + j) * per_word_dur
                w_end = w_start + per_word_dur
                clean = w.strip(".,!?:;\"'()[]{}")
                is_kw = clean in keywords_set
                word_timings.append({
                    "word": w,
                    "clean": clean,
                    "start": w_start,
                    "end": w_end,
                    "is_keyword": is_kw,
                })

            chunks.append({
                "start": c_start,
                "end": c_end,
                "words": word_timings,
            })
            i += len(group)
    return chunks


def build_scene_schedule(script_segments, total_duration):
    """Calculates exact start and end times for each visual shot."""
    schedule = []
    total_weights = sum(s[1] for s in script_segments)
    curr = 0.0
    for idx, seg in enumerate(script_segments):
        text, weight, scene_key, motion_type = seg
        seg_duration = (weight / total_weights) * total_duration
        schedule.append({
            "idx": idx,
            "scene_key": scene_key,
            "motion": motion_type,
            "start": curr,
            "end": curr + seg_duration,
            "text": text,
        })
        curr += seg_duration
    return schedule


def create_vignette_overlay(width, height):
    """Creates a cinematic radial vignette to keep focus locked in the center."""
    vignette = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(vignette)
    cx, cy = width // 2, height // 2
    max_dist = math.sqrt(cx ** 2 + cy ** 2)
    for r in range(int(max_dist), int(width * 0.4), -25):
        alpha = int(145 * ((r - width * 0.4) / (max_dist - width * 0.4)) ** 1.8)
        alpha = min(170, max(0, alpha))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(0, 0, 0, alpha), width=26)
    return vignette


def get_scene_frame(scene_img, t_rel, dur, motion_type, target_w=1080, target_h=1920, shake=0):
    """Applies dynamic cinematic camera motion to the pre-scaled scene frame."""
    nw, nh = scene_img.size
    if nw < target_w or nh < target_h:
        base_scale = max(target_w / nw, target_h / nh) * 1.15
        nw, nh = int(nw * base_scale), int(nh * base_scale)
    progress = max(0.0, min(1.0, t_rel / max(0.1, dur)))

    if motion_type in ("fast_push", "push_in"):
        zoom = 1.05 + 0.22 * (progress ** 0.8)
        pan_x = int(24 * math.sin(progress * math.pi))
        pan_y = int(18 * progress)
    elif motion_type in ("dramatic_pull", "zoom_out"):
        zoom = 1.26 - 0.20 * (progress ** 0.8)
        pan_x = int(20 * math.cos(progress * math.pi))
        pan_y = int(-15 * progress)
    elif motion_type in ("whip_pan_left", "pan_left"):
        zoom = 1.14
        pan_x = int(95 - 190 * progress)
        pan_y = int(14 * math.sin(progress * 2 * math.pi))
    elif motion_type in ("whip_pan_right", "pan_right"):
        zoom = 1.14
        pan_x = int(-95 + 190 * progress)
        pan_y = int(14 * math.cos(progress * 2 * math.pi))
    elif motion_type == "punch_zoom":
        zoom = 1.10 + 0.16 * math.sin(min(1.0, progress * 3.5) * math.pi / 2)
        pan_x = int(10 * math.sin(progress * 6))
        pan_y = int(15 * progress)
    elif motion_type == "bounce_in":
        zoom = 1.08 + 0.05 * math.sin(progress * 4 * math.pi)
        pan_x = int(15 * math.sin(progress * 3 * math.pi))
        pan_y = int(10 * math.cos(progress * 3 * math.pi))
    else:
        zoom = 1.06 + 0.08 * progress
        pan_x, pan_y = 0, 0

    if shake > 0:
        pan_x += int(shake * math.sin(t_rel * 45))
        pan_y += int(shake * math.cos(t_rel * 40))

    zw, zh = int(nw * zoom), int(nh * zoom)
    scaled = scene_img.resize((zw, zh), Image.Resampling.BILINEAR)

    crop_x = max(0, min(zw - target_w, (zw - target_w) // 2 + pan_x))
    crop_y = max(0, min(zh - target_h, (zh - target_h) // 2 + pan_y))
    return scaled.crop((crop_x, crop_y, crop_x + target_w, crop_y + target_h))


def _pick_bg_track(topic: dict) -> Path:
    category = topic.get("category", "")
    cat_map = CHANNEL_CONFIG.get("category_music_map", {})
    track_name = cat_map.get(category) or CHANNEL_CONFIG.get("default_music_track", "comfortable_mystery_2.mp3")
    candidate = ASSETS_DIR / track_name
    if candidate.exists():
        return candidate
    for fallback_name in ("comfortable_mystery_2.mp3", "smoking_gun.mp3", "the_escalation.mp3"):
        p = ASSETS_DIR / fallback_name
        if p.exists():
            return p
    return ASSETS_DIR / track_name


def render_multi_scene_shorts(audio_path, duration, timed_subs, out_video_path, scene_assets=None):
    width, height = 1080, 1920
    fps = 30
    total_frames = int(duration * fps)

    print("Loading visual scene assets...")
    active_assets = scene_assets if scene_assets else SCENE_ASSETS
    loaded_scenes = {}
    fallback_bg = _create_atmospheric_fallback(width, height)

    for k, p in active_assets.items():
        if p and Path(p).exists():
            try:
                im = Image.open(p).convert("RGB")
            except Exception as e:
                print(f"Warning: could not open {p} for {k}: {e}, using atmospheric backdrop.")
                im = fallback_bg
        else:
            im = fallback_bg

        # Pre-scale once so per-frame zoom/crop stays fast even on huge images
        sw, sh = im.size
        base_scale = max(width / sw, height / sh) * 1.15
        pre_w, pre_h = max(width, int(sw * base_scale)), max(height, int(sh * base_scale))
        if abs(pre_w - sw) > 20 or abs(pre_h - sh) > 20:
            im = im.resize((pre_w, pre_h), Image.Resampling.LANCZOS)
        loaded_scenes[k] = im

    if loaded_scenes:
        first_valid = next(iter(loaded_scenes.values()))
    else:
        first_valid = fallback_bg

    schedule = build_scene_schedule(TOPIC["script"], duration)
    keywords_set = set(TOPIC.get("keywords", []))
    kinetic_chunks = build_kinetic_word_schedule(timed_subs, keywords_set)

    font_main = _load_font(FONT_PATH, 74)
    font_active = _load_font(FONT_PATH, 84)

    vignette_overlay = create_vignette_overlay(width, height)
    white_flash = Image.new("RGB", (width, height), (255, 255, 255))

    mixed_audio = OUTPUT_DIR / f"{TOPIC['id']}_voice_mixed.mp3"
    bg_track = _pick_bg_track(TOPIC)
    bg_vol = float(CHANNEL_CONFIG.get("music_volume", 0.11))
    print(f"Mixing background score ({bg_track.name} at {int(bg_vol * 100)}% volume)...")

    fade_out_start = max(1.0, duration - 2.0)
    if bg_track.exists():
        mix_cmd = [
            FFMPEG_BIN, "-y",
            "-i", str(audio_path),
            "-stream_loop", "-1",
            "-i", str(bg_track),
            "-filter_complex",
            f"[0:a]volume=1.0[v]; [1:a]volume={bg_vol:.2f},afade=t=in:ss=0:d=0.5,afade=t=out:st={fade_out_start:.2f}:d=2[bg]; [v][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "[aout]",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            str(mixed_audio),
        ]
    else:
        mix_cmd = [
            FFMPEG_BIN, "-y",
            "-i", str(audio_path),
            "-f", "lavfi",
            "-i", "aevalsrc=0.04*sin(2*PI*110*t)+0.025*sin(2*PI*146.83*t)+0.02*sin(2*PI*220*t):s=24000",
            "-filter_complex",
            f"[0:a]volume=1.0[v]; [1:a]volume=0.18,afade=t=in:ss=0:d=0.8,afade=t=out:st={fade_out_start:.2f}:d=2[bg]; [v][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "[aout]",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            str(mixed_audio),
        ]
    subprocess.run(mix_cmd, capture_output=True)
    if not mixed_audio.exists():
        mixed_audio = audio_path

    ffmpeg_cmd = [
        FFMPEG_BIN, "-y",
        "-nostats", "-loglevel", "error",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "rgb24",
        "-r", str(fps),
        "-i", "-",
        "-i", str(mixed_audio),
        "-c:v", "libx264",
        "-preset", "faster",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(out_video_path),
    ]

    pipe = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    print(f"Rendering {total_frames} frames ({duration:.1f}s) across {len(schedule)} scenes...")

    crossfade_dur = 0.22
    shake_keywords = {"EXPLOSION", "COLLAPSED", "DISAPPEARED", "SHAKING", "SHOCKWAVE", "TSUNAMI", "ERUPTED", "FLATTENED", "VANISHED"}

    for f in range(total_frames):
        t = f / fps

        active_scene = schedule[0]
        next_scene = None
        for i, s in enumerate(schedule):
            if s["start"] <= t <= s["end"]:
                active_scene = s
                if i + 1 < len(schedule):
                    next_scene = schedule[i + 1]
                break

        t_rel = t - active_scene["start"]
        dur = active_scene["end"] - active_scene["start"]
        cur_img = loaded_scenes.get(active_scene["scene_key"], first_valid)

        shake_amt = 0
        if any(kw in active_scene["text"].upper() for kw in shake_keywords):
            if 0.2 < t_rel < 1.3:
                shake_amt = 10

        # 1. Base frame render with camera motion
        frame = get_scene_frame(cur_img, t_rel, dur, active_scene["motion"], width, height, shake=shake_amt)

        # 2. Subtle flash cut on scene boundary
        if t_rel < 0.09:
            flash_alpha = 0.20 * (1.0 - t_rel / 0.09)
            frame = Image.blend(frame, white_flash, flash_alpha)

        # 3. Fast crossfade near scene exit
        time_to_end = active_scene["end"] - t
        if next_scene and 0 <= time_to_end < crossfade_dur:
            alpha = (crossfade_dur - time_to_end) / crossfade_dur
            next_img = loaded_scenes.get(next_scene["scene_key"], first_valid)
            next_frame = get_scene_frame(
                next_img, 0.0, next_scene["end"] - next_scene["start"], next_scene["motion"], width, height
            )
            frame = Image.blend(frame, next_frame, alpha * 0.8)

        # 4. Cinematic vignette
        frame.paste(vignette_overlay, (0, 0), vignette_overlay)

        # 5. Center-screen kinetic captions (Shorts safe reading zone)
        active_chunk = None
        for c in kinetic_chunks:
            if c["start"] <= t <= c["end"]:
                active_chunk = c
                break

        if active_chunk:
            draw = ImageDraw.Draw(frame)
            center_y = height // 2 + 120

            chunk_elements = []
            for w_info in active_chunk["words"]:
                is_active = w_info["start"] <= t <= w_info["end"]
                fnt = font_active if is_active else font_main
                text_word = w_info["word"]
                bbox = draw.textbbox((0, 0), text_word, font=fnt)
                word_w = bbox[2] - bbox[0]
                chunk_elements.append({
                    "word": text_word,
                    "font": fnt,
                    "width": word_w,
                    "is_active": is_active,
                    "is_keyword": w_info["is_keyword"],
                })

            total_chunk_w = sum(e["width"] for e in chunk_elements) + (len(chunk_elements) - 1) * 24
            curr_x = max(40, (width - total_chunk_w) // 2)

            for e in chunk_elements:
                if e["is_active"] or e["is_keyword"]:
                    color = "#FFE600"
                    stroke_w = 12
                else:
                    color = "#FFFFFF"
                    stroke_w = 9

                draw.text(
                    (curr_x + 6, center_y + 6),
                    e["word"],
                    font=e["font"],
                    fill=(0, 0, 0, 180),
                )
                draw.text(
                    (curr_x, center_y),
                    e["word"],
                    font=e["font"],
                    fill=color,
                    stroke_width=stroke_w,
                    stroke_fill="black",
                )
                curr_x += e["width"] + 24

        pipe.stdin.write(frame.tobytes())

    pipe.stdin.close()
    pipe.wait()
    if pipe.returncode != 0:
        err = pipe.stderr.read().decode(errors="replace")
        raise RuntimeError(f"FFmpeg render error: {err}")
    print(f"Short successfully generated at: {out_video_path}")


def main():
    print(f"=== HIDDEN ATLAS SHORTS GENERATOR: {TOPIC['title']} ===")
    audio_path = OUTPUT_DIR / f"{TOPIC['id']}_voice.mp3"
    duration, timed_subs = asyncio.run(generate_voiceover(TOPIC["script"], audio_path))
    out_video = FINAL_DIR / f"{TOPIC['id']}_shorts_multiscene.mp4"
    render_multi_scene_shorts(audio_path, duration, timed_subs, out_video)


if __name__ == "__main__":
    main()
