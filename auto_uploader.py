#!/usr/bin/env python3
"""
Hidden Atlas — Automated YouTube Uploader for /final directory
- Detects unuploaded .mp4 videos in the /final folder
- Pairs them with their corresponding metadata JSON
- Uploads directly via YouTube Data API v3
- Tracks uploaded videos in uploaded_registry.json to prevent duplicates
"""

import os
import sys
import time
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent
FINAL_DIR = BASE_DIR / "final"
REGISTRY_FILE = FINAL_DIR / "uploaded_registry.json"
CONFIG_FILE = BASE_DIR / "channel_config.json"

CLIENT_SECRETS_FILE = BASE_DIR / "client_secret.json"
if not CLIENT_SECRETS_FILE.exists():
    alt = BASE_DIR / "client_secrets.json"
    if alt.exists():
        CLIENT_SECRETS_FILE = alt

TOKEN_FILE = BASE_DIR / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
ANALYTICS_EXTENDED_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def load_channel_config() -> dict:
    defaults = {
        "channel_name": "Hidden Atlas",
        "channel_tagline": "Explore Beyond the Obvious.",
        "category_id": "27",
        "default_privacy": "public",
        "default_hashtags": "#shorts #HiddenAtlas #mystery #history #documentary",
        "default_tags": ["shorts", "Hidden Atlas", "mystery", "history", "documentary"],
    }
    if CONFIG_FILE.exists():
        try:
            defaults.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return defaults


CHANNEL_CONFIG = load_channel_config()


def load_registry():
    if REGISTRY_FILE.exists():
        try:
            return json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_registry(registry):
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_FILE.write_text(json.dumps(registry, indent=2), encoding="utf-8")


def get_authenticated_service(include_analytics_scopes: bool = False):
    """Authenticates using stored token or initiates OAuth flow."""
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    target_scopes = ANALYTICS_EXTENDED_SCOPES if include_analytics_scopes else SCOPES
    creds = None
    if TOKEN_FILE.exists():
        # Preserve existing token's granted scopes so old upload-only tokens keep refreshing seamlessly
        try:
            token_scopes = json.loads(TOKEN_FILE.read_text(encoding="utf-8")).get("scopes") or SCOPES
        except Exception:
            token_scopes = SCOPES
        if include_analytics_scopes and not set(ANALYTICS_SCOPES_ONLY := ANALYTICS_EXTENDED_SCOPES).issubset(set(token_scopes)):
            creds = None
        else:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), token_scopes)

    if not creds or not creds.valid:
        refreshed = False
        if creds and creds.expired and creds.refresh_token:
            print("Refreshing expired OAuth token...")
            try:
                creds.refresh(Request())
                refreshed = True
            except Exception as refresh_err:
                print(f"OAuth refresh failed: {refresh_err}")
                if os.getenv("GITHUB_ACTIONS"):
                    print(
                        "ERROR: YOUTUBE_TOKEN_JSON secret is expired or revoked. "
                        "Run `python auto_uploader.py --auth-only` locally and update the YOUTUBE_TOKEN_JSON GitHub Secret."
                    )
                    sys.exit(1)
                creds = None

        if not refreshed:
            if not CLIENT_SECRETS_FILE.exists():
                print("\n" + "=" * 70)
                print("MISSING: client_secret.json")
                print("=" * 70)
                print("To connect your Hidden Atlas YouTube channel, create a Google Cloud OAuth key:")
                print("1. Go to Google Cloud Console: https://console.cloud.google.com")
                print("2. Create a project (e.g. 'Hidden-Atlas-Automation')")
                print("3. Go to 'APIs & Services' -> 'Library' -> search 'YouTube Data API v3' -> ENABLE")
                print("4. Configure 'OAuth consent screen' (External, add your channel Gmail as a Test User)")
                print("5. Go to 'Credentials' -> 'Create Credentials' -> 'OAuth client ID'")
                print("   - Application type: 'Desktop app'")
                print("   - Name: 'Hidden Atlas Uploader'")
                print("6. Download the JSON file, rename it to 'client_secret.json', and place it in:")
                print(f"   {BASE_DIR / 'client_secret.json'}")
                print("7. Run: .venv\\Scripts\\python.exe auto_uploader.py --auth-only")
                print("=" * 70 + "\n")
                sys.exit(1)

            print("Opening browser for 1-time YouTube Studio OAuth authorization...")
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS_FILE), target_scopes)
            creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
        print("[OK] Authentication token saved to token.json.")

    return build("youtube", "v3", credentials=creds)


def find_metadata_for_video(video_path: Path):
    """Finds matching metadata JSON for a given video."""
    stem = video_path.stem
    short_stem = stem.replace("_shorts_multiscene", "")
    candidates = [
        video_path.with_name(f"{stem}_metadata.json"),
        video_path.with_name(f"{short_stem}_metadata.json"),
        video_path.with_suffix(".json"),
    ]
    for c in candidates:
        if c.exists():
            try:
                return json.loads(c.read_text(encoding="utf-8"))
            except Exception:
                pass

    clean_title = short_stem.replace("_", " ").title()
    return {
        "title": f"{clean_title} #shorts",
        "description": (
            f"{CHANNEL_CONFIG['channel_name']} — {CHANNEL_CONFIG['channel_tagline']}\n\n"
            f"{CHANNEL_CONFIG['default_hashtags']}"
        ),
        "tags": CHANNEL_CONFIG["default_tags"],
        "privacy": CHANNEL_CONFIG.get("default_privacy", "public"),
    }


def delete_video_assets(video_path: Path):
    """Deletes the video file, metadata, intermediate files, and wipes temp scene images after verified upload."""
    stem = video_path.stem
    short_stem = stem.replace("_shorts_multiscene", "")

    if video_path.exists():
        video_path.unlink()
        print(f"Deleted uploaded video: {video_path.name}")

    for mf in [
        video_path.with_name(f"{stem}_metadata.json"),
        video_path.with_name(f"{short_stem}_metadata.json"),
        video_path.with_suffix(".json"),
    ]:
        if mf.exists():
            mf.unlink()
            print(f"Deleted metadata file: {mf.name}")

    output_dir = BASE_DIR / "output"
    if output_dir.exists():
        prefix = short_stem.replace("_shorts", "")
        for f in output_dir.iterdir():
            if f.is_file() and prefix.lower() in f.name.lower():
                f.unlink()
                print(f"Cleaned intermediate file: {f.name}")

    try:
        import asset_fetcher
        asset_fetcher.wipe_temp_scene_assets()
    except Exception as e:
        print(f"Notice: could not auto-wipe temp scenes: {e}")


def upload_video(youtube, video_path: Path, metadata: dict, privacy_override: str | None = None):
    from googleapiclient.http import MediaFileUpload

    title = metadata.get("title", f"{video_path.stem} #shorts")
    if "#shorts" not in title.lower():
        title = f"{title} #shorts"

    description = metadata.get(
        "description",
        f"{CHANNEL_CONFIG['channel_name']} — {CHANNEL_CONFIG['channel_tagline']}\n\n{CHANNEL_CONFIG['default_hashtags']}",
    )
    tags = metadata.get("tags", CHANNEL_CONFIG["default_tags"])
    clean_tags = [t.lstrip("#") for t in tags]

    privacy_status = privacy_override or metadata.get("privacy") or CHANNEL_CONFIG.get("default_privacy", "public")

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": clean_tags[:50],
            "categoryId": str(CHANNEL_CONFIG.get("category_id", "27")),
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
        },
    }
    if metadata.get("contains_synthetic_media"):
        body["status"]["containsSyntheticMedia"] = True

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=1024 * 1024 * 4,
        resumable=True,
    )

    print(f"\nUploading to YouTube ({privacy_status}): {title}")
    print(f"File: {video_path.name} ({round(video_path.stat().st_size / (1024 * 1024), 1)} MB)")

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            progress = int(status.progress() * 100)
            print(f"  Uploading: {progress}% complete...", end="\r", flush=True)

    video_id = response.get("id")
    video_url = f"https://youtube.com/shorts/{video_id}"
    print(f"\n[OK] SUCCESS! Uploaded to YouTube:")
    print(f"  URL: {video_url}")
    return video_id, video_url


def process_unuploaded_videos(privacy_override: str | None = None, keep_local: bool = False):
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    registry = load_registry()

    all_videos = sorted(list(FINAL_DIR.glob("*.mp4")))
    if not all_videos:
        print("No .mp4 video files found in /final folder.")
        return 0

    pending = [v for v in all_videos if v.name not in registry]
    if not pending:
        print(f"All {len(all_videos)} video(s) in /final are already uploaded! (Tracked in uploaded_registry.json)")
        return 0

    print(f"Found {len(pending)} unuploaded video(s) in /final:")
    for v in pending:
        print(f"  - {v.name}")

    youtube = get_authenticated_service()

    for v in pending:
        metadata = find_metadata_for_video(v)
        try:
            video_id, video_url = upload_video(youtube, v, metadata, privacy_override=privacy_override)
            registry[v.name] = {
                "youtube_id": video_id,
                "url": video_url,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "title": metadata.get("title", v.stem),
                "privacy": privacy_override or metadata.get("privacy", CHANNEL_CONFIG.get("default_privacy", "public")),
            }
            save_registry(registry)
            if not keep_local:
                delete_video_assets(v)
        except Exception as e:
            print(f"[ERROR] Error uploading {v.name}: {e}")

    print("\nBatch processing complete.")
    return len(pending)


def main():
    parser = argparse.ArgumentParser(description="Upload unuploaded Shorts from /final to YouTube")
    parser.add_argument("--watch", action="store_true", help="Run as watcher checking /final every 5 minutes")
    parser.add_argument("--auth-only", action="store_true", help="Authorize YouTube channel and save token.json without uploading")
    parser.add_argument("--include-analytics-scopes", action="store_true", help="Request read-only YouTube Analytics scopes during --auth-only")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], help="Override upload privacy status")
    parser.add_argument("--keep-local", action="store_true", help="Keep local video and metadata files after upload")
    args = parser.parse_args()

    if args.auth_only:
        get_authenticated_service(include_analytics_scopes=args.include_analytics_scopes)
        print("YouTube channel authorization verified and ready for automated uploads.")
        return

    if args.watch:
        print("Started Hidden Atlas YouTube Uploader watcher (checking every 5 minutes)...")
        while True:
            try:
                process_unuploaded_videos(privacy_override=args.privacy, keep_local=args.keep_local)
            except Exception as e:
                print(f"Watcher error: {e}")
            time.sleep(300)
    else:
        process_unuploaded_videos(privacy_override=args.privacy, keep_local=args.keep_local)


if __name__ == "__main__":
    main()
