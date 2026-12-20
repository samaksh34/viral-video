#!/usr/bin/env python3
"""
Hidden Atlas — Hybrid Visual Generation Router
Selects and prepares per-scene visual media according to the storyboard:
  1. procedural_3d   -> Procedural NumPy/Pillow 3D & scientific visualization (zero cost)
  2. ai_video        -> Optional fal.ai / Gemini Veo I2V clip when API key is configured
  3. ai_image        -> Optional fal.ai FLUX / Gemini Image keyframe when API key is configured
  4. reference_layered -> Authentic Wikimedia reference + multi-plane atmospheric particle overlay
Always falls back gracefully so no scene is ever left blank.
"""

from __future__ import annotations

import os
import json
import urllib.request
from pathlib import Path
from typing import Any


def available_ai_providers() -> dict[str, bool]:
    return {
        "fal_ai": bool(os.getenv("FAL_KEY")),
        "gemini": bool(os.getenv("GEMINI_API_KEY")),
    }


def _try_fal_image(prompt: str, out_path: Path) -> bool:
    """Optional FLUX keyframe generation via fal.ai when FAL_KEY is set."""
    fal_key = os.getenv("FAL_KEY")
    if not fal_key:
        return False
    try:
        payload = json.dumps({
            "prompt": f"Cinematic historical documentary scene, 3D realistic lighting, vertical 9:16 framing, {prompt}",
            "image_size": "portrait_16_9",
            "num_inference_steps": 4,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://fal.run/fal-ai/flux/schnell",
            data=payload,
            headers={
                "Authorization": f"Key {fal_key}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        images = data.get("images") or []
        if images and images[0].get("url"):
            with urllib.request.urlopen(images[0]["url"], timeout=30) as ir:
                out_path.write_bytes(ir.read())
            return out_path.exists() and out_path.stat().st_size > 10000
    except Exception as e:
        print(f"  [WARN] Optional fal.ai image generation skipped: {e}")
    return False


def resolve_scene_media(
    storyboard: dict[str, Any],
    reference_paths: dict[str, Path],
    asset_manifest: dict[str, dict],
    output_dir: Path,
) -> dict[str, Any]:
    """
    Resolves concrete visual instructions & provenance for every scene in the storyboard.
    Returns a rendering plan dict keyed by scene_key plus synthetic-media audit flags.
    """
    providers = available_ai_providers()
    topic_id = storyboard.get("topic_id", "topic")
    clips_dir = output_dir / "generated_assets"
    clips_dir.mkdir(parents=True, exist_ok=True)

    scene_plan: dict[str, dict[str, Any]] = {}
    authentic_count = 0
    procedural_count = 0
    ai_generated_count = 0

    for scene in storyboard.get("scenes", []):
        key = scene["scene_key"]
        engine = scene.get("engine", "reference_layered")
        ref_path = reference_paths.get(key)
        ref_meta = asset_manifest.get(key, {})
        resolved_method = engine
        media_path = ref_path

        if engine == "ai_image" and providers["fal_ai"]:
            gen_img = clips_dir / f"{topic_id}_{key}_ai.jpg"
            if gen_img.exists() or _try_fal_image(scene.get("visual_action", ""), gen_img):
                media_path = gen_img
                ai_generated_count += 1
            else:
                resolved_method = "reference_layered"
                authentic_count += 1
        elif engine == "procedural_3d":
            procedural_count += 1
            if ref_path:
                authentic_count += 1
        else:
            resolved_method = "reference_layered"
            authentic_count += 1

        scene_plan[key] = {
            "scene_key": key,
            "beat_role": scene.get("beat_role", "development"),
            "engine": resolved_method,
            "procedural_preset": scene.get("procedural_preset"),
            "media_path": str(media_path) if media_path else None,
            "reference_source": ref_meta.get("source", "fallback"),
            "reference_license": ref_meta.get("license", "unknown"),
            "sfx_cue": scene.get("sfx_cue", "whoosh_soft"),
            "label": _scene_hud_label(scene),
        }

    total = max(1, len(storyboard.get("scenes", [])))
    provenance = {
        "topic_id": topic_id,
        "total_scenes": total,
        "procedural_scenes": procedural_count,
        "ai_generated_scenes": ai_generated_count,
        "authentic_reference_scenes": authentic_count,
        "contains_synthetic_media": ai_generated_count > 0,
        "providers_active": providers,
        "scenes": scene_plan,
    }
    (output_dir / f"{topic_id}_visual_provenance.json").write_text(
        json.dumps(provenance, indent=2), encoding="utf-8"
    )
    return provenance


def _scene_hud_label(scene: dict[str, Any]) -> str:
    preset = scene.get("procedural_preset")
    if preset == "pyramid_muon_cutaway":
        return "MUON SCAN • INTERNAL VOID"
    if preset == "cosmic_void_3d":
        return "3D COSMIC MAP • DEEP SPACE"
    if preset == "geological_strata":
        return "SUBSURFACE CROSS-SECTION"
    if preset == "map_radar_pinpoint":
        return "SITE TELEMETRY SCAN"
    return ""
