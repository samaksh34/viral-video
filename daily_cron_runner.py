#!/usr/bin/env python3
"""
Hidden Atlas — Autonomous YouTube Shorts Creator & Uploader
- Picks the next unused topic from topics.json
- Fetches visual assets, synthesizes documentary voiceover, renders 1080x1920 Short
- Automatically uploads directly to your connected YouTube channel and logs the result
- Supports --render-only for local preview/testing without uploading
"""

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
REGISTRY_FILE = FINAL_DIR / "uploaded_registry.json"

import pipeline
import auto_uploader
import asset_fetcher


def log_event(message: str):
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    line = f"[{timestamp}] {message}"
    print(line)
    with open(UPLOAD_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    parser = argparse.ArgumentParser(description="Hidden Atlas automated Shorts generator & uploader")
    parser.add_argument("--render-only", action="store_true", help="Generate video and metadata in /final without uploading to YouTube")
    parser.add_argument("--topic-id", help="Run a specific topic ID from topics.json instead of the next unuploaded one")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], help="Override upload privacy status")
    parser.add_argument("--keep-local", action="store_true", help="Keep local video and intermediate files after uploading")
    args = parser.parse_args()

    cfg = pipeline.CHANNEL_CONFIG
    log_event(f"=== STARTING {cfg['channel_name'].upper()} AUTOPILOT RUN ===")

    if not TOPICS_FILE.exists():
        log_event("ERROR: topics.json not found!")
        sys.exit(1)

    topics = json.loads(TOPICS_FILE.read_text(encoding="utf-8"))
    registry = auto_uploader.load_registry()

    chosen_topic = None
    if args.topic_id:
        for t in topics:
            if t["id"] == args.topic_id:
                chosen_topic = t
                break
        if not chosen_topic:
            log_event(f"ERROR: Topic ID '{args.topic_id}' not found in topics.json.")
            sys.exit(1)
    else:
        for t in topics:
            video_name = f"{t['id']}_shorts_multiscene.mp4"
            if video_name not in registry:
                chosen_topic = t
                break

    if not chosen_topic:
        log_event("All scheduled topics in topics.json have already been uploaded! Add more topics to topics.json.")
        sys.exit(0)

    log_event(f"Selected Topic: '{chosen_topic['title']}' (ID: {chosen_topic['id']})")

    # 1. Fetch Dynamic Topic-Specific Visual Assets
    log_event("Wiping leftover temporary scene images...")
    asset_fetcher.wipe_temp_scene_assets()
    log_event(f"Fetching scene images for '{chosen_topic['id']}'...")
    scene_assets = asset_fetcher.fetch_scene_assets(chosen_topic)
    log_event(f"Staged {len(scene_assets)} scene assets.")

    # 2. Synthesize Documentary Voiceover
    audio_path = pipeline.OUTPUT_DIR / f"{chosen_topic['id']}_voice.mp3"
    log_event(f"Synthesizing voiceover ({cfg['voice']} at {cfg['voice_rate']})...")
    duration, timed_subs = asyncio.run(
        pipeline.generate_voiceover(chosen_topic["script"], audio_path)
    )
    log_event(f"Audio synthesized: {duration:.2f}s with {len(timed_subs)} subtitle timestamps.")

    # 3. Render Multi-Scene Video
    out_video = FINAL_DIR / f"{chosen_topic['id']}_shorts_multiscene.mp4"
    if out_video.exists():
        out_video.unlink()
    log_event(f"Rendering 1080x1920 Short to: {out_video.name}...")
    chosen_topic["keywords"] = set(chosen_topic.get("keywords", []))
    pipeline.TOPIC = chosen_topic
    pipeline.render_multi_scene_shorts(audio_path, duration, timed_subs, out_video, scene_assets=scene_assets)
    log_event("Rendering complete.")

    # Save a local preview copy when not in CI
    if not os.getenv("GITHUB_ACTIONS"):
        preview_copy = BASE_DIR / f"preview_{chosen_topic['id']}.mp4"
        shutil.copy2(out_video, preview_copy)
        log_event(f"Saved local preview copy to: {preview_copy.name}")

    # 4. Save Metadata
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
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.render_only:
        log_event(f"Render-only mode complete. Video ready at: {out_video}")
        log_event("=== RENDER-ONLY RUN FINISHED ===")
        return

    # 5. Upload to YouTube
    log_event("Connecting to YouTube Data API for automatic upload...")
    youtube = auto_uploader.get_authenticated_service()
    video_id, video_url = auto_uploader.upload_video(youtube, out_video, meta, privacy_override=args.privacy)

    # 6. Record to Registry
    registry[out_video.name] = {
        "youtube_id": video_id,
        "url": video_url,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "title": chosen_topic["title"],
        "privacy": meta["privacy"],
    }
    auto_uploader.save_registry(registry)
    if not args.keep_local:
        log_event(f"Cleaning up local video file and temp assets for {out_video.name}...")
        auto_uploader.delete_video_assets(out_video)

    log_event(f"SUCCESS! Short uploaded and published at: {video_url}")
    log_event("=== AUTOPILOT RUN FINISHED ===")


if __name__ == "__main__":
    main()
