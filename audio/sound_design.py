#!/usr/bin/env python3
"""
Hidden Atlas — Synchronized Documentary Foley & Transition Sound Design
Synthesizes subtle non-intrusive SFX cues aligned to storyboard timestamps:
  - sub_boom      : Deep cinematic opening drop
  - sonar_pulse   : Crisp high-tech scan ping
  - deep_rumble   : Low earth/stone vibration
  - cosmic_shimmer: Soft harmonic space pad swell
  - reveal_swell  : Subtle rising tension shimmer
  - whoosh_soft   : Gentle air transition between scenes
"""

from __future__ import annotations

import wave
import math
from pathlib import Path
import numpy as np


def _synth_cue(cue_type: str, sr: int = 24000) -> np.ndarray:
    if cue_type == "sub_boom":
        dur = 0.85
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        freq = 92 * np.exp(-2.8 * t) + 36
        env = np.exp(-4.2 * t) * np.minimum(1.0, t / 0.02)
        return 0.45 * np.sin(2 * math.pi * np.cumsum(freq) / sr) * env

    if cue_type == "sonar_pulse":
        dur = 0.55
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        env = np.exp(-6.5 * t) * np.minimum(1.0, t / 0.008)
        return 0.25 * (np.sin(2 * math.pi * 880 * t) + 0.4 * np.sin(2 * math.pi * 1320 * t)) * env

    if cue_type == "deep_rumble":
        dur = 1.1
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        rng = np.random.default_rng(7)
        noise = rng.normal(0, 0.15, len(t))
        low = np.sin(2 * math.pi * 48 * t) + 0.5 * np.sin(2 * math.pi * 72 * t)
        env = np.sin(math.pi * t / dur) ** 1.4
        return 0.28 * (low * 0.7 + noise * 0.3) * env

    if cue_type == "cosmic_shimmer":
        dur = 1.2
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        env = np.sin(math.pi * t / dur) ** 1.5
        sig = (
            np.sin(2 * math.pi * 330 * t) * 0.4
            + np.sin(2 * math.pi * 495 * t) * 0.3
            + np.sin(2 * math.pi * 660 * t) * 0.2
        )
        return 0.18 * sig * env

    if cue_type == "reveal_swell":
        dur = 0.9
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        env = (t / dur) ** 1.6 * np.exp(-2.2 * np.maximum(0, t - dur * 0.7))
        freq = 140 + 180 * (t / dur)
        return 0.24 * np.sin(2 * math.pi * np.cumsum(freq) / sr) * env

    # whoosh_soft
    dur = 0.32
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    rng = np.random.default_rng(19)
    noise = rng.normal(0, 1.0, len(t))
    # Simple moving-average lowpass for soft air whoosh
    kernel = np.ones(18) / 18.0
    soft = np.convolve(noise, kernel, mode="same")
    env = np.sin(math.pi * t / dur) ** 1.8
    return 0.14 * soft * env


def build_foley_track(schedule: list[dict], total_duration: float, out_wav_path: Path, storyboard: dict | None = None) -> Path:
    """Builds a synchronized documentary Foley track matching scene transitions."""
    sr = 24000
    n_samples = max(sr, int(math.ceil(total_duration * sr)))
    mix = np.zeros(n_samples, dtype=np.float32)

    sb_by_key = {}
    if storyboard:
        for sc in storyboard.get("scenes", []):
            sb_by_key[sc["scene_key"]] = sc

    for idx, sc in enumerate(schedule):
        start_idx = int(max(0.0, sc["start"]) * sr)
        cue = "sub_boom" if idx == 0 else sb_by_key.get(sc["scene_key"], {}).get("sfx_cue", "whoosh_soft")
        sig = _synth_cue(cue, sr=sr).astype(np.float32)
        end_idx = min(n_samples, start_idx + len(sig))
        if end_idx > start_idx:
            mix[start_idx:end_idx] += sig[: end_idx - start_idx]

    # Soft limiter to keep Foley well below voice level
    mix = np.clip(mix, -0.65, 0.65)
    pcm = (mix * 32767.0).astype(np.int16)

    with wave.open(str(out_wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    return out_wav_path
