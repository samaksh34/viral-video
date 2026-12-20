#!/usr/bin/env python3
"""
Hidden Atlas — Winner-Learning Database & Performance Diagnostic Engine
Stores production characteristics + multi-checkpoint YouTube metrics (24h, 72h, 7d, 28d),
diagnoses retention/hook bottlenecks, and computes conservative group-level score boosts.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

DB_FILE = Path(__file__).resolve().parent / "performance_db.json"


def load_performance_db() -> dict[str, Any]:
    if DB_FILE.exists():
        try:
            return json.loads(DB_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"videos": {}, "group_summary": {}}


def save_performance_db(db: dict[str, Any]) -> None:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    DB_FILE.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")


def record_production_entry(
    video_id: str,
    topic: dict[str, Any],
    hook_report: dict[str, Any],
    storyboard: dict[str, Any],
    visual_provenance: dict[str, Any],
    qa_report: dict[str, Any],
    duration: float,
    uploaded_at: str,
) -> None:
    """Records production characteristics of an uploaded Short for future analytics correlation."""
    db = load_performance_db()
    total_sc = max(1, visual_provenance.get("total_scenes", 1))
    db["videos"][video_id] = {
        "youtube_id": video_id,
        "topic_id": topic.get("id"),
        "title": topic.get("title"),
        "category": topic.get("category"),
        "pillar": topic.get("pillar"),
        "topic_score": topic.get("topic_score"),
        "hook_style": hook_report.get("selected_style"),
        "hook_text": hook_report.get("selected_hook"),
        "duration_seconds": round(duration, 2),
        "scene_count": storyboard.get("scene_count"),
        "procedural_scenes": visual_provenance.get("procedural_scenes", 0),
        "ai_generated_scenes": visual_provenance.get("ai_generated_scenes", 0),
        "authentic_ratio": round(visual_provenance.get("authentic_reference_scenes", 0) / total_sc, 2),
        "qa_score": qa_report.get("total_score"),
        "uploaded_at": uploaded_at,
        "checkpoints": {},
        "diagnostics": [],
    }
    save_performance_db(db)


def diagnose_short_metrics(metrics: dict[str, Any]) -> list[dict[str, str]]:
    """
    Applies the diagnostic hypotheses only on non-missing metrics.
    Never treats missing values as zero.
    """
    findings: list[dict[str, str]] = []
    stayed = metrics.get("stayed_to_watch_pct")
    apv = metrics.get("average_percentage_viewed")
    shares_1k = metrics.get("shares_per_1k")
    subs_1k = metrics.get("subs_per_1k")
    views = metrics.get("views")

    if stayed is not None and stayed < 60.0:
        findings.append({
            "diagnosis": "weak_opening_hypothesis",
            "action": "Test stronger first-frame visual contrast and clearer 0-3s hook.",
        })
    if stayed is not None and stayed >= 65.0 and apv is not None and apv < 70.0:
        findings.append({
            "diagnosis": "middle_retention_drop",
            "action": "Tighten middle explanation beats and add visual micro-reveals every 3-5s.",
        })
    if apv is not None and apv >= 75.0 and shares_1k is not None and shares_1k < 2.0:
        findings.append({
            "diagnosis": "low_share_payoff",
            "action": "Strengthen final payoff reveal and curiosity implication.",
        })
    if apv is not None and apv >= 75.0 and subs_1k is not None and subs_1k < 1.5:
        findings.append({
            "diagnosis": "low_subscription_conversion",
            "action": "Sharpen Hidden Atlas editorial identity and recurring pillar continuity.",
        })
    if apv is not None and apv >= 75.0 and views is not None and views < 500:
        findings.append({
            "diagnosis": "external_demand_or_competition",
            "action": "Good retention with limited reach; keep controlled pillar testing before concluding.",
        })
    return findings


def get_pillar_learning_boosts(min_group_samples: int = 3) -> dict[str, float]:
    """
    Computes conservative (+/- 6 pt max) pillar score adjustments from group medians
    only once a pillar has >= min_group_samples Shorts with recorded APV/views.
    """
    db = load_performance_db()
    by_pillar: dict[str, list[float]] = {}
    all_apvs: list[float] = []

    for v in db.get("videos", {}).values():
        checkpoints = v.get("checkpoints") or {}
        latest = checkpoints.get("28d") or checkpoints.get("7d") or checkpoints.get("72h") or checkpoints.get("24h")
        if not latest:
            continue
        apv = latest.get("average_percentage_viewed")
        pillar = v.get("pillar")
        if apv is not None and pillar:
            by_pillar.setdefault(pillar, []).append(float(apv))
            all_apvs.append(float(apv))

    if len(all_apvs) < min_group_samples:
        return {}

    global_med = statistics.median(all_apvs)
    boosts: dict[str, float] = {}
    for pillar, vals in by_pillar.items():
        if len(vals) >= min_group_samples:
            diff = statistics.median(vals) - global_med
            boosts[pillar] = max(-6.0, min(6.0, round(diff * 0.25, 2)))
    return boosts
