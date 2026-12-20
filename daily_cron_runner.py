#!/usr/bin/env python3
"""
Hidden Atlas — Intelligent Autonomous YouTube Shorts Pipeline
Flow:
  1. Analytics learning boosts -> 100-pt Topic Scorer & Pillar Experiment Selector
  2. Factual Readiness & Visual Feasibility Verification
  3. 5-Candidate Hook Optimizer + Beat-by-Beat Storyboard Planner
  4. Wikimedia Reference Provenance + Hybrid Procedural 3D / AI Generation Router
  5. Edge TTS Voiceover + Synchronized Foley SFX + Hybrid 1080x1920 30fps Render
  6. 5-Gate Pre-Publication Quality Assurance (Frame Inspector + Audio Inspector)
  7. Idempotent YouTube Upload + Registry & Performance DB Recording
"""

from __future__ import annotations

import os
import sys
import json
import shutil
import asyncio
import argparse
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent
TOPICS_FILE = BASE_DIR / "topics.json"
FINAL_DIR = BASE_DIR / "final"
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_LOG = LOGS_DIR / "daily_uploads.log"
FINAL_DIR.mkdir(parents=True, exist_ok=True)

import pipeline
import auto_uploader
import asset_fetcher
from research import topic_scorer, fact_verifier
from creative import hook_optimizer, storyboard_planner
from visual import generation_router
from quality import publish_gate
from analytics import learning_engine


def log_event(message: str):
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    line = f"[{timestamp}] {message}"
    print(line)
    with open(UPLOAD_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    parser = argparse.ArgumentParser(description="Hidden Atlas intelligent Shorts generator & uploader")
    parser.add_argument("--render-only", action="store_true", help="Generate video, QA report, and metadata without uploading")
    parser.add_argument("--topic-id", help="Run a specific topic ID from topics.json")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], help="Override upload privacy status")
    parser.add_argument("--keep-local", action="store_true", help="Keep local video and intermediate files after uploading")
    parser.add_argument("--baseline", action="store_true", help="Render without procedural 3D upgrades (comparison baseline)")
    args = parser.parse_args()

    cfg = pipeline.CHANNEL_CONFIG
    log_event(f"=== STARTING {cfg['channel_name'].upper()} INTELLIGENT PIPELINE ===")

    if not TOPICS_FILE.exists():
        log_event("ERROR: topics.json not found!")
        sys.exit(1)

    topics = json.loads(TOPICS_FILE.read_text(encoding="utf-8"))
    registry = auto_uploader.load_registry()

    # 1. Learning Boosts & Scored Topic Selection
    learning_boosts = {}
    if (cfg.get("analytics") or {}).get("learning_enabled", True):
        min_samples = int((cfg.get("analytics") or {}).get("min_group_samples", 3))
        learning_boosts = learning_engine.get_pillar_learning_boosts(min_group_samples=min_samples)

    chosen_topic = None
    selection_info = {}
    if args.topic_id:
        for t in topics:
            if t["id"] == args.topic_id:
                chosen_topic = dict(t)
                ev = topic_scorer.score_topic(chosen_topic, learning_boosts=learning_boosts)
                chosen_topic["pillar"] = ev["pillar"]
                chosen_topic["topic_score"] = ev["score"]
                chosen_topic["score_breakdown"] = ev["breakdown"]
                selection_info = {"decision": ev["decision"], "score": ev["score"], "pillar": ev["pillar"]}
                break
        if not chosen_topic:
            log_event(f"ERROR: Topic ID '{args.topic_id}' not found in topics.json.")
            sys.exit(1)
    else:
        min_score = int((cfg.get("topic_selection") or {}).get("min_score", 70))
        chosen_topic, selection_info = topic_scorer.select_next_topic(
            topics, registry, learning_boosts=learning_boosts, min_score=min_score
        )

    if not chosen_topic:
        log_event("All scheduled topics in topics.json have already been uploaded! Add more topics to topics.json.")
        sys.exit(0)

    log_event(
        f"Selected Topic: '{chosen_topic['title']}' (ID: {chosen_topic['id']} | "
        f"Pillar: {chosen_topic.get('pillar')} | Score: {chosen_topic.get('topic_score')}/100)"
    )

    # 2. Factual Readiness & Visual Feasibility Verification
    fact_report = fact_verifier.verify_topic_readiness(chosen_topic)
    if not fact_report["passed"]:
        log_event(f"PREFLIGHT REJECTED '{chosen_topic['id']}': {fact_report['issues']}")
        sys.exit(1)
    if fact_report["warnings"]:
        log_event(f"Preflight warnings: {fact_report['warnings']}")

    # 3. 5-Candidate Hook Optimization & Beat-by-Beat Storyboard
    hook_report = hook_optimizer.optimize_hook(chosen_topic)
    log_event(
        f"Hook selected ({hook_report['selected_style']}, {hook_report['selected_score']}/100): "
        f"\"{hook_report['selected_hook']}\""
    )
    if chosen_topic.get("script") and hook_report.get("selected_hook"):
        chosen_topic["script"][0][0] = hook_report["selected_hook"]

    providers = generation_router.available_ai_providers()
    vis_cfg = cfg.get("visual_engine") or {}
    storyboard = storyboard_planner.build_storyboard(
        chosen_topic,
        hook_result=hook_report,
        ai_video_enabled=(not args.baseline) and vis_cfg.get("enable_ai_video_if_configured", False) and providers["fal_ai"],
        ai_image_enabled=(not args.baseline) and vis_cfg.get("enable_ai_image_if_configured", True) and providers["fal_ai"],
    )
    if args.baseline:
        for sc in storyboard["scenes"]:
            sc["engine"] = "reference_layered"
            sc["procedural_preset"] = None

    (pipeline.OUTPUT_DIR / f"{chosen_topic['id']}_storyboard.json").write_text(
        json.dumps(storyboard, indent=2), encoding="utf-8"
    )

    # 4. Reference Asset Fetch + Provenance + Hybrid Visual Router
    log_event("Wiping leftover temporary scene images...")
    asset_fetcher.wipe_temp_scene_assets()
    log_event(f"Fetching authentic reference assets for '{chosen_topic['id']}'...")
    scene_assets, asset_manifest = asset_fetcher.fetch_scene_assets_with_manifest(chosen_topic)
    visual_provenance = generation_router.resolve_scene_media(
        storyboard, scene_assets, asset_manifest, pipeline.OUTPUT_DIR
    )
    log_event(
        f"Visual routing ready: {visual_provenance['procedural_scenes']} procedural 3D, "
        f"{visual_provenance['ai_generated_scenes']} AI, "
        f"{visual_provenance['authentic_reference_scenes']} reference-backed."
    )

    # 5. Synthesize Documentary Voiceover
    audio_path = pipeline.OUTPUT_DIR / f"{chosen_topic['id']}_voice.mp3"
    log_event(f"Synthesizing voiceover ({cfg['voice']} at {cfg['voice_rate']})...")
    duration, timed_subs = asyncio.run(
        pipeline.generate_voiceover(chosen_topic["script"], audio_path)
    )
    log_event(f"Audio synthesized: {duration:.2f}s with {len(timed_subs)} subtitle timestamps.")

    # 6. Render Hybrid Multi-Scene Video
    out_video = FINAL_DIR / f"{chosen_topic['id']}_shorts_multiscene.mp4"
    if out_video.exists():
        out_video.unlink()
    log_event(f"Rendering 1080x1920 Short to: {out_video.name}...")
    topic_for_render = dict(chosen_topic)
    topic_for_render["keywords"] = set(chosen_topic.get("keywords", []))
    pipeline.TOPIC = topic_for_render
    pipeline.render_multi_scene_shorts(
        audio_path,
        duration,
        timed_subs,
        out_video,
        scene_assets=scene_assets,
        visual_provenance=visual_provenance if not args.baseline else None,
        storyboard=storyboard if not args.baseline else None,
    )
    log_event("Rendering complete.")

    # 7. Automated 5-Gate Quality Assurance
    qa_cfg = cfg.get("qa_gate") or {}
    schedule = pipeline.build_scene_schedule(chosen_topic["script"], duration, timed_subs=timed_subs)
    qa_report = publish_gate.run_publish_qa(
        chosen_topic,
        out_video,
        schedule,
        fact_report,
        hook_report,
        storyboard,
        visual_provenance,
        pipeline.OUTPUT_DIR,
        min_score=int(qa_cfg.get("min_score", 85)),
    )
    log_event(
        f"QA Gate: {qa_report['status'].upper()} ({qa_report['total_score']}/100) | "
        f"Defects: {qa_report['critical_defects']}"
    )

    if qa_cfg.get("enabled", True) and not qa_report["approved"] and not args.baseline:
        log_event(
            f"ERROR: Upload blocked by QA gate for '{chosen_topic['id']}'. "
            f"Defective scenes: {qa_report['defective_scene_keys']}"
        )
        sys.exit(1)

    if not os.getenv("GITHUB_ACTIONS"):
        preview_name = f"preview_{chosen_topic['id']}{'_baseline' if args.baseline else ''}.mp4"
        preview_copy = BASE_DIR / preview_name
        shutil.copy2(out_video, preview_copy)
        log_event(f"Saved local preview copy to: {preview_copy.name}")

    # 8. Save Metadata
    meta_path = FINAL_DIR / f"{chosen_topic['id']}_metadata.json"
    hashtags = chosen_topic.get("hashtags") or cfg.get("default_hashtags", "#shorts #HiddenAtlas")
    question = chosen_topic.get("engagement_question", "What else might still be hidden beneath the surface?")
    meta = {
        "title": chosen_topic["title"],
        "description": (
            f"{chosen_topic['hook']}\n\n"
            f"{question}\n\n"
            f"{cfg['channel_name']} — {cfg['channel_tagline']}\n\n"
            f"{hashtags}"
        ),
        "tags": chosen_topic.get("tags", cfg.get("default_tags", [])),
        "privacy": args.privacy or chosen_topic.get("privacy") or cfg.get("default_privacy", "public"),
        "pinned_comment": question,
        "video_file": str(out_video),
        "duration_seconds": round(duration, 2),
        "qa_score": qa_report["total_score"],
        "contains_synthetic_media": visual_provenance.get("contains_synthetic_media", False),
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.render_only:
        log_event(f"Render-only mode complete. Video ready at: {out_video}")
        log_event("=== RENDER-ONLY RUN FINISHED ===")
        return

    # 9. Upload to YouTube (idempotent: only recorded after verified upload)
    log_event("Connecting to YouTube Data API for automatic upload...")
    youtube = auto_uploader.get_authenticated_service()
    video_id, video_url = auto_uploader.upload_video(youtube, out_video, meta, privacy_override=args.privacy)

    uploaded_at = datetime.now(timezone.utc).isoformat()
    registry[out_video.name] = {
        "youtube_id": video_id,
        "url": video_url,
        "uploaded_at": uploaded_at,
        "title": chosen_topic["title"],
        "privacy": meta["privacy"],
        "pillar": chosen_topic.get("pillar"),
        "qa_score": qa_report["total_score"],
    }
    auto_uploader.save_registry(registry)

    learning_engine.record_production_entry(
        video_id,
        chosen_topic,
        hook_report,
        storyboard,
        visual_provenance,
        qa_report,
        duration,
        uploaded_at,
    )

    if not args.keep_local:
        log_event(f"Cleaning up local video file and temp assets for {out_video.name}...")
        auto_uploader.delete_video_assets(out_video)

    log_event(f"SUCCESS! Short uploaded and published at: {video_url}")
    log_event("=== AUTOPILOT RUN FINISHED ===")


if __name__ == "__main__":
    main()
