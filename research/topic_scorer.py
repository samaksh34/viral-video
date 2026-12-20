#!/usr/bin/env python3
"""
Hidden Atlas — 100-Point Topic Intelligence & Pillar Allocation Scorer
Rubric:
  - Curiosity / emotional impact : 20
  - Broad audience appeal        : 15
  - Visual storytelling potential: 20
  - Evidence & source quality    : 15
  - Novelty / differentiation    : 10
  - Search & topic demand        : 10
  - Audience / channel fit       : 10
Total = 100
Thresholds:
  - 80-100: priority
  - 70-79 : eligible
  - 55-69 : rewrite
  - < 55  : hold
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PILLAR_TARGETS_30 = {
    "pillar_a_ancient_structures": 12,
    "pillar_b_hidden_places": 8,
    "pillar_c_lost_civilizations": 6,
    "pillar_d_space_science": 4,
}

PILLAR_BY_CATEGORY = {
    "ancient_history": "pillar_a_ancient_structures",
    "hidden_places": "pillar_b_hidden_places",
    "lost_civilizations": "pillar_c_lost_civilizations",
    "space": "pillar_d_space_science",
    "science": "pillar_d_space_science",
    "unexplained": "pillar_b_hidden_places",
    "true_stories": "other_experiment",
}

HIGH_CURIOSITY_TERMS = {
    "hidden", "secret", "sealed", "lost", "vanished", "void", "unknown",
    "never", "unexplained", "impossible", "million", "thousand", "ancient",
    "deep", "underwater", "underground", "chamber", "cosmic", "forbidden",
}

VISUAL_STRONG_TERMS = {
    "pyramid", "glacier", "trench", "void", "galaxy", "nebula", "cave",
    "temple", "city", "wall", "statue", "lake", "volcano", "ocean", "island",
    "monument", "tomb", "map", "crater", "planet", "moon", "radar", "laser",
}


def classify_pillar(topic: dict[str, Any]) -> str:
    if topic.get("pillar") in PILLAR_TARGETS_30:
        return topic["pillar"]
    cat = (topic.get("category") or "").lower()
    text = f"{topic.get('id', '')} {topic.get('title', '')} {topic.get('hook', '')}".lower()
    if any(k in text for k in ("pyramid", "temple", "wall", "tomb", "megalith", "baalbek", "ellora", "sacsayhuaman")):
        return "pillar_a_ancient_structures"
    if any(k in text for k in ("glacier", "cave", "lake", "trench", "richat", "hessdalen", "mariana", "blood falls")):
        return "pillar_b_hidden_places"
    if any(k in text for k in ("lost city", "heracleion", "petra", "angkor", "nan madol", "mohenjo", "skara brae", "derinkuyu", "yonaguni")):
        return "pillar_c_lost_civilizations"
    return PILLAR_BY_CATEGORY.get(cat, "other_experiment")


def score_topic(topic: dict[str, Any], learning_boosts: dict[str, float] | None = None) -> dict[str, Any]:
    """Computes the deterministic 100-point editorial score for a topic."""
    if isinstance(topic.get("score_breakdown"), dict) and topic.get("score"):
        total = int(topic["score"])
        breakdown = dict(topic["score_breakdown"])
    else:
        title = (topic.get("title") or "").lower()
        hook = (topic.get("hook") or "").lower()
        script = topic.get("script") or []
        full_text = f"{title} {hook} " + " ".join(seg[0].lower() for seg in script)
        words = set(full_text.replace("#shorts", "").split())

        curiosity_hits = len(words & HIGH_CURIOSITY_TERMS)
        curiosity = min(20, 12 + curiosity_hits * 2)
        if hook.startswith("did you know"):
            curiosity = max(6, curiosity - 6)

        pillar = classify_pillar(topic)
        broad_appeal = 14 if pillar != "other_experiment" else 11
        if len(topic.get("title", "")) <= 65:
            broad_appeal = min(15, broad_appeal + 1)

        queries = topic.get("scene_queries") or {}
        visual_hits = len(words & VISUAL_STRONG_TERMS)
        visual_potential = min(20, 8 + min(6, len(queries)) + min(6, visual_hits * 2))

        sources = topic.get("sources") or []
        evidence_quality = 14 if sources else (13 if len(queries) >= 5 else 10)

        novelty = 9 if pillar in PILLAR_TARGETS_30 else 7
        if topic.get("fallback_query"):
            novelty = min(10, novelty + 1)

        tags = topic.get("tags") or []
        search_demand = min(10, 6 + min(4, len(tags) // 2))

        channel_fit = 10 if pillar in PILLAR_TARGETS_30 else 7

        breakdown = {
            "curiosity_impact": curiosity,
            "broad_appeal": broad_appeal,
            "visual_potential": visual_potential,
            "evidence_quality": evidence_quality,
            "novelty": novelty,
            "search_demand": search_demand,
            "channel_fit": channel_fit,
        }
        total = sum(breakdown.values())

    pillar = classify_pillar(topic)
    if learning_boosts and pillar in learning_boosts:
        total = max(0, min(100, int(round(total + learning_boosts[pillar]))))

    if total >= 80:
        decision = "priority"
    elif total >= 70:
        decision = "eligible"
    elif total >= 55:
        decision = "rewrite"
    else:
        decision = "hold"

    return {
        "id": topic.get("id"),
        "pillar": pillar,
        "score": total,
        "decision": decision,
        "breakdown": breakdown,
    }


def select_next_topic(
    topics: list[dict[str, Any]],
    registry: dict[str, Any],
    learning_boosts: dict[str, float] | None = None,
    min_score: int = 70,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """
    Selects the best unuploaded topic respecting:
      1. Not already in registry
      2. Editorial score >= min_score (falls back to highest available if queue has only lower scores)
      3. Remaining deficit in the 30-Short Pillar A-D experiment
    """
    pending = [t for t in topics if f"{t['id']}_shorts_multiscene.mp4" not in registry]
    if not pending:
        return None, {"reason": "queue_empty"}

    # Count current experiment pillar usage across already uploaded topics (last 30)
    topic_by_id = {t["id"]: t for t in topics}
    recent_uploaded = list(registry.keys())[-30:]
    pillar_counts = {k: 0 for k in PILLAR_TARGETS_30}
    for fname in recent_uploaded:
        tid = fname.replace("_shorts_multiscene.mp4", "")
        if tid in topic_by_id:
            p = classify_pillar(topic_by_id[tid])
            if p in pillar_counts:
                pillar_counts[p] += 1

    scored_candidates = []
    for idx, t in enumerate(pending):
        ev = score_topic(t, learning_boosts=learning_boosts)
        pillar = ev["pillar"]
        deficit = max(0, PILLAR_TARGETS_30.get(pillar, 0) - pillar_counts.get(pillar, 0))
        eligible = ev["score"] >= min_score
        scored_candidates.append({
            "idx": idx,
            "topic": t,
            "eval": ev,
            "eligible": eligible,
            "pillar_deficit": deficit,
        })

    # Prefer eligible topics; prioritize pillars still needing samples, then highest score, then original order
    scored_candidates.sort(
        key=lambda c: (
            1 if c["eligible"] else 0,
            1 if c["pillar_deficit"] > 0 else 0,
            c["eval"]["score"],
            -c["idx"],
        ),
        reverse=True,
    )

    chosen = scored_candidates[0]
    chosen_topic = dict(chosen["topic"])
    chosen_topic["pillar"] = chosen["eval"]["pillar"]
    chosen_topic["topic_score"] = chosen["eval"]["score"]
    chosen_topic["score_breakdown"] = chosen["eval"]["breakdown"]
    return chosen_topic, {
        "decision": chosen["eval"]["decision"],
        "score": chosen["eval"]["score"],
        "pillar": chosen["eval"]["pillar"],
        "pillar_counts_recent30": pillar_counts,
        "candidates_evaluated": len(scored_candidates),
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    topics = json.loads((root / "topics.json").read_text(encoding="utf-8"))
    reg_path = root / "final" / "uploaded_registry.json"
    registry = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {}
    chosen, info = select_next_topic(topics, registry)
    print("Selection report:", json.dumps(info, indent=2))
    if chosen:
        print("Selected:", chosen["id"], "|", chosen["title"])
