#!/usr/bin/env python3
"""
Hidden Atlas — Beat-by-Beat Storyboard & Hybrid Medium Planner
Converts a topic into timestamped production beats:
  0-3s   Hook
  3-6s   Curiosity
  6-12s  Development
  12-18s Micro-reveal
  18-25s Main payoff
  25-30s Final twist
  30-32s Loop
Routes each scene to the best visual medium:
  - procedural_3d (Three.js/NumPy 3D & scientific cross-sections)
  - ai_video (Kling/Wan/Veo I2V when API key is configured)
  - ai_image (FLUX/Gemini keyframe when API key is configured)
  - reference_layered (Parallax-layered authentic Wikimedia evidence + atmospheric particles)
"""

from __future__ import annotations

from typing import Any

BEAT_ROLES = ["hook", "curiosity", "development", "micro_reveal", "payoff", "loop"]


def _infer_procedural_preset(topic: dict[str, Any], scene_key: str, text: str) -> str | None:
    tid = (topic.get("id") or "").lower()
    cat = (topic.get("category") or "").lower()
    t_low = text.lower()

    # Reserve at most 1-2 signature procedural scenes per Short so visuals never repeat
    if "pyramid" in tid or "khufu" in t_low or ("muon" in t_low and "pyramid" in tid):
        if scene_key == "scene_2":
            return "pyramid_muon_cutaway"
        if scene_key == "scene_1":
            return "map_radar_pinpoint"
        return None
    if cat == "space" or any(w in t_low for w in ("galaxy", "galaxies", "void", "light-years", "cosmos")):
        if scene_key in ("hook", "scene_2"):
            return "cosmic_void_3d"
        return None
    if any(w in tid for w in ("blood_falls", "lake_vostok", "movile_cave", "derinkuyu", "mariana")):
        if scene_key == "scene_2":
            return "geological_strata"
        if scene_key == "scene_1":
            return "map_radar_pinpoint"
        return None
    if any(w in t_low for w in ("map", "radar", "location", "coast", "valley", "sahara", "peru")):
        if scene_key == "scene_1":
            return "map_radar_pinpoint"
    return None


def _pick_sfx_cue(text: str, beat_role: str) -> str:
    t_low = text.lower()
    if beat_role == "hook":
        return "sub_boom"
    if any(w in t_low for w in ("muon", "radar", "laser", "lidar", "radio", "signal", "scan")):
        return "sonar_pulse"
    if any(w in t_low for w in ("quake", "collapse", "erupt", "explosion", "slam", "shockwave")):
        return "deep_rumble"
    if any(w in t_low for w in ("space", "star", "cosmos", "galaxy", "nebula", "void")):
        return "cosmic_shimmer"
    if beat_role in ("micro_reveal", "payoff"):
        return "reveal_swell"
    return "whoosh_soft"


def build_storyboard(
    topic: dict[str, Any],
    hook_result: dict[str, Any] | None = None,
    ai_video_enabled: bool = False,
    ai_image_enabled: bool = False,
) -> dict[str, Any]:
    """Builds a structured scene-by-scene production storyboard for a topic."""
    script = topic.get("script") or []
    scene_queries = topic.get("scene_queries") or {}
    total_weight = sum(float(seg[1]) for seg in script) or 1.0

    scenes: list[dict[str, Any]] = []
    curr_t = 0.0
    for idx, seg in enumerate(script):
        text, weight, scene_key, motion_type = seg[0], float(seg[1]), seg[2], seg[3]
        if idx == 0 and hook_result and hook_result.get("selected_hook"):
            text = hook_result["selected_hook"]

        beat_role = BEAT_ROLES[min(idx, len(BEAT_ROLES) - 1)]
        if idx == len(script) - 1:
            beat_role = "loop"

        est_dur = (weight / total_weight) * 32.0
        preset = _infer_procedural_preset(topic, scene_key, text)

        if preset:
            engine = "procedural_3d"
        elif ai_video_enabled and beat_role in ("hook", "payoff"):
            engine = "ai_video"
        elif ai_image_enabled and beat_role in ("curiosity", "micro_reveal"):
            engine = "ai_image"
        else:
            engine = "reference_layered"

        query = scene_queries.get(scene_key, topic.get("fallback_query") or topic.get("title", ""))
        visual_action = (
            f"Documentary beat ({beat_role}) with {engine}: {query}. "
            f"Camera executes {motion_type} synced to '{text[:60]}...'."
        )

        scenes.append({
            "idx": idx,
            "scene_key": scene_key,
            "beat_role": beat_role,
            "narration": text,
            "weight": weight,
            "est_start": round(curr_t, 2),
            "est_end": round(curr_t + est_dur, 2),
            "motion": motion_type,
            "engine": engine,
            "procedural_preset": preset,
            "reference_query": query,
            "visual_action": visual_action,
            "sfx_cue": _pick_sfx_cue(text, beat_role),
            "on_screen_hook": (topic.get("on_screen_hook") or "").upper() if idx == 0 else "",
        })
        curr_t += est_dur

    opening_text = scenes[0]["narration"] if scenes else ""
    closing_text = scenes[-1]["narration"] if scenes else ""
    loop_verified = closing_text.endswith("?") or any(
        w in closing_text.lower() for w in ("hidden", "inside", "still", "what", "why", "how")
    )

    return {
        "topic_id": topic.get("id"),
        "title": topic.get("title"),
        "pillar": topic.get("pillar", "unknown"),
        "estimated_duration_s": round(curr_t, 2),
        "scene_count": len(scenes),
        "loop_verified": loop_verified,
        "opening_text": opening_text,
        "closing_text": closing_text,
        "scenes": scenes,
    }
