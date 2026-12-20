#!/usr/bin/env python3
"""
Hidden Atlas — 5-Gate Weighted Pre-Publication QA System
Weights (Total 100):
  - Story and hook             : 20
  - Animation and motion       : 25
  - Visual consistency         : 15
  - Cinematography/composition : 10
  - Audio and narration        : 10
  - Captions and editing       : 10
  - Factual authenticity       : 10
Release policy:
  - 90-100: approved
  - 85-89 : approved only if zero critical defects
  - < 85 or any critical defect: rejected
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from quality.frame_inspector import inspect_video_frames
from quality.audio_inspector import inspect_audio_stream


def run_publish_qa(
    topic: dict[str, Any],
    video_path: Path,
    schedule: list[dict],
    fact_report: dict[str, Any],
    hook_report: dict[str, Any],
    storyboard: dict[str, Any],
    visual_provenance: dict[str, Any],
    output_dir: Path,
    min_score: int = 85,
) -> dict[str, Any]:
    topic_id = topic.get("id", "topic")
    frame_report = inspect_video_frames(video_path, schedule, output_dir, topic_id)
    audio_report = inspect_audio_stream(video_path)

    critical_defects: list[str] = []
    if not video_path.exists() or video_path.stat().st_size < 100_000:
        critical_defects.append("Final MP4 missing or smaller than 100 KB.")
    if not frame_report.get("specs_ok"):
        critical_defects.append(f"Video specs below baseline (1080x1920 @ 30fps): {frame_report.get('probe')}")
    if frame_report.get("black_scenes"):
        critical_defects.append(f"Black/empty frames detected in scenes: {frame_report['black_scenes']}")
    if frame_report.get("frozen_scenes"):
        critical_defects.append(f"Frozen/static scenes detected: {frame_report['frozen_scenes']}")
    if audio_report.get("silent_audio"):
        critical_defects.append("Audio stream appears silent.")
    if not fact_report.get("passed"):
        critical_defects.extend(fact_report.get("issues", ["Failed factual readiness gate."]))

    # 1. Story & Hook (20)
    hook_score_norm = min(20, int(round((hook_report.get("selected_score", 85) / 100.0) * 20)))
    if not storyboard.get("loop_verified"):
        hook_score_norm = max(14, hook_score_norm - 2)

    # 2. Animation & Motion (25)
    avg_motion = frame_report.get("avg_interframe_motion", 0.0)
    proc_scenes = visual_provenance.get("procedural_scenes", 0)
    ai_scenes = visual_provenance.get("ai_generated_scenes", 0)
    anim_score = 19 if avg_motion >= 2.0 else (15 if avg_motion >= 0.8 else 8)
    if proc_scenes > 0 or ai_scenes > 0:
        anim_score = min(25, anim_score + 5)
    else:
        anim_score = min(25, anim_score + 3)

    # 3. Visual Consistency (15)
    dup_count = len(frame_report.get("duplicate_adjacent_pairs", []))
    consistency_score = max(8, 15 - dup_count * 3)

    # 4. Cinematography & Composition (10)
    cine_score = 10 if frame_report.get("specs_ok") and not frame_report.get("black_scenes") else 5

    # 5. Audio & Narration (10)
    audio_score = 10 if audio_report.get("passed") else (7 if not audio_report.get("silent_audio") else 2)

    # 6. Captions & Editing (10)
    dur = frame_report.get("probe", {}).get("duration", 32.0)
    editing_score = 10 if 20.0 <= dur <= 42.0 else 7

    # 7. Factual Authenticity (10)
    factual_score = 10 if fact_report.get("passed") else 3

    breakdown = {
        "story_and_hook": hook_score_norm,
        "animation_and_motion": anim_score,
        "visual_consistency": consistency_score,
        "cinematography": cine_score,
        "audio_and_narration": audio_score,
        "captions_and_editing": editing_score,
        "factual_authenticity": factual_score,
    }
    total_score = sum(breakdown.values())

    approved = (len(critical_defects) == 0) and (total_score >= min_score)
    status = "approved" if (approved and total_score >= 90) else ("approved_conditional" if approved else "rejected")

    report = {
        "topic_id": topic_id,
        "status": status,
        "approved": approved,
        "total_score": total_score,
        "breakdown": breakdown,
        "critical_defects": critical_defects,
        "frame_inspection": frame_report,
        "audio_inspection": audio_report,
        "defective_scene_keys": sorted(set(frame_report.get("black_scenes", []) + frame_report.get("frozen_scenes", []))),
    }
    (output_dir / f"{topic_id}_qa_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
