#!/usr/bin/env python3
"""Hidden Atlas — Audio Quality & Clipping Inspector."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

FFMPEG_BIN = shutil.which("ffmpeg") or "ffmpeg"


def inspect_audio_stream(video_path: Path) -> dict:
    cmd = [
        FFMPEG_BIN, "-i", str(video_path),
        "-af", "volumedetect",
        "-vn", "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    mean_match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    max_match = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr)

    mean_db = float(mean_match.group(1)) if mean_match else -99.0
    max_db = float(max_match.group(1)) if max_match else -99.0

    silent_audio = mean_db < -45.0
    clipping_risk = max_db >= -0.05

    return {
        "mean_volume_db": mean_db,
        "max_volume_db": max_db,
        "silent_audio": silent_audio,
        "clipping_risk": clipping_risk,
        "passed": (not silent_audio) and (not clipping_risk),
    }
