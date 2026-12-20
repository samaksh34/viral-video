#!/usr/bin/env python3
"""
Hidden Atlas — YouTube Analytics Collector & Studio CSV Importer
- Queries YouTube Data API & YouTube Analytics API when read-only analytics scopes are present
- Supports importing YouTube Studio CSV exports for Shorts-specific metrics (Shown in feed,
  Stayed to watch %, Swiped away %) without ever fabricating unavailable fields
"""

from __future__ import annotations

import csv
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

from analytics.learning_engine import load_performance_db, save_performance_db, diagnose_short_metrics

BASE_DIR = Path(__file__).resolve().parent.parent
TOKEN_FILE = BASE_DIR / "token.json"
REGISTRY_FILE = BASE_DIR / "final" / "uploaded_registry.json"

ANALYTICS_SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def _checkpoint_for_age_hours(age_hours: float) -> str:
    if age_hours >= 28 * 24:
        return "28d"
    if age_hours >= 7 * 24:
        return "7d"
    if age_hours >= 72:
        return "72h"
    return "24h"


def sync_from_youtube_api() -> dict:
    """Fetches available Data API + Analytics API metrics if token.json carries read-only scopes."""
    if not TOKEN_FILE.exists():
        return {"status": "no_token", "updated": 0}

    token_data = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    granted_scopes = set(token_data.get("scopes") or [])
    if not ({"https://www.googleapis.com/auth/yt-analytics.readonly"} <= granted_scopes):
        return {
            "status": "scope_missing",
            "message": "Run `python auto_uploader.py --auth-only --include-analytics-scopes` to enable automatic API sync, or import YouTube Studio CSV via --import-csv.",
            "updated": 0,
        }

    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), list(granted_scopes))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    yt_data = build("youtube", "v3", credentials=creds)
    yt_analytics = build("youtubeAnalytics", "v2", credentials=creds)

    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8")) if REGISTRY_FILE.exists() else {}
    db = load_performance_db()
    now = datetime.now(timezone.utc)
    updated = 0

    for fname, rec in registry.items():
        vid = rec.get("youtube_id")
        if not vid:
            continue
        uploaded_str = rec.get("uploaded_at", now.isoformat()).replace("Z", "+00:00")
        uploaded_dt = datetime.fromisoformat(uploaded_str)
        age_hours = max(0.0, (now - uploaded_dt).total_seconds() / 3600.0)
        cp = _checkpoint_for_age_hours(age_hours)

        stat_resp = yt_data.videos().list(part="statistics", id=vid).execute()
        items = stat_resp.get("items") or []
        stats = items[0].get("statistics", {}) if items else {}

        start_date = uploaded_dt.strftime("%Y-%m-%d")
        end_date = now.strftime("%Y-%m-%d")
        ana_resp = yt_analytics.reports().query(
            ids="channel==MINE",
            startDate=start_date,
            endDate=end_date,
            metrics="views,likes,comments,shares,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
            filters=f"video=={vid}",
        ).execute()
        rows = ana_resp.get("rows") or []
        row = rows[0] if rows else []

        views = int(row[0]) if len(row) > 0 else (int(stats["viewCount"]) if "viewCount" in stats else None)
        likes = int(row[1]) if len(row) > 1 else (int(stats["likeCount"]) if "likeCount" in stats else None)
        comments = int(row[2]) if len(row) > 2 else (int(stats["commentCount"]) if "commentCount" in stats else None)
        shares = int(row[3]) if len(row) > 3 else None
        avd = float(row[5]) if len(row) > 5 else None
        apv = float(row[6]) if len(row) > 6 else None
        subs = int(row[7]) if len(row) > 7 else None

        entry = db["videos"].setdefault(vid, {"youtube_id": vid, "title": rec.get("title"), "uploaded_at": rec.get("uploaded_at"), "checkpoints": {}})
        metrics = {
            "reported_at": now.isoformat(),
            "source": "youtube_analytics_api",
            "views": views,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "average_view_duration": avd,
            "average_percentage_viewed": apv,
            "subscribers_gained": subs,
            "likes_per_1k": round((likes / views) * 1000, 2) if (views and likes is not None) else None,
            "shares_per_1k": round((shares / views) * 1000, 2) if (views and shares is not None) else None,
            "subs_per_1k": round((subs / views) * 1000, 2) if (views and subs is not None) else None,
        }
        entry["checkpoints"][cp] = metrics
        entry["diagnostics"] = diagnose_short_metrics(metrics)
        updated += 1

    save_performance_db(db)
    return {"status": "ok", "updated": updated}


def import_studio_csv(csv_path: Path) -> int:
    """Imports metrics from a YouTube Studio CSV export without inventing missing fields."""
    db = load_performance_db()
    now_iso = datetime.now(timezone.utc).isoformat()
    imported = 0
    with open(csv_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            vid = (row.get("Content") or row.get("Video ID") or "").strip()
            if not vid or vid.lower() == "total":
                continue

            def _num(col_names):
                for c in col_names:
                    val = row.get(c)
                    if val is not None and str(val).strip() not in ("", "-", "—"):
                        try:
                            return float(str(val).replace("%", "").replace(",", "").strip())
                        except Exception:
                            pass
                return None

            views = _num(["Views", "Engaged views"])
            stayed = _num(["Stayed to watch (%)", "Viewed (vs. swiped away)"])
            apv = _num(["Average percentage viewed (%)"])
            avd = _num(["Average view duration"])
            likes = _num(["Likes"])
            shares = _num(["Shares"])
            subs = _num(["Subscribers"])

            entry = db["videos"].setdefault(vid, {"youtube_id": vid, "title": row.get("Video title", vid), "checkpoints": {}})
            metrics = {
                "reported_at": now_iso,
                "source": f"studio_csv:{csv_path.name}",
                "views": views,
                "stayed_to_watch_pct": stayed,
                "average_view_duration": avd,
                "average_percentage_viewed": apv,
                "likes": likes,
                "shares": shares,
                "subscribers_gained": subs,
                "shares_per_1k": round((shares / views) * 1000, 2) if (views and shares is not None) else None,
                "subs_per_1k": round((subs / views) * 1000, 2) if (views and subs is not None) else None,
            }
            entry["checkpoints"]["studio_latest"] = metrics
            entry["diagnostics"] = diagnose_short_metrics(metrics)
            imported += 1

    save_performance_db(db)
    return imported


def main():
    parser = argparse.ArgumentParser(description="Hidden Atlas YouTube Analytics Sync")
    parser.add_argument("--import-csv", type=Path, help="Import YouTube Studio CSV export")
    args = parser.parse_args()

    if args.import_csv:
        cnt = import_studio_csv(args.import_csv)
        print(f"Imported {cnt} video rows from {args.import_csv.name}")
    else:
        res = sync_from_youtube_api()
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
