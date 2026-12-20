#!/usr/bin/env python3
"""
Hidden Atlas — 5-Approach Hook Generator & Scorer
Evaluates five distinct hook styles (Shock, Curiosity, Contradiction, Scale, Mystery)
on clarity, factual accuracy, novelty, visual impact, and curiosity.
"""

from __future__ import annotations

from typing import Any

BANNED_PREFIXES = ("hello", "welcome", "did you know", "today we", "in this video")


def _score_hook_candidate(hook_text: str, style: str, topic: dict[str, Any]) -> dict[str, Any]:
    text_l = hook_text.strip().lower()
    words = hook_text.split()
    wc = len(words)

    # Clarity: crisp 10-22 words performs best in first 3 seconds
    clarity = 20 if 10 <= wc <= 22 else (16 if 7 <= wc <= 26 else 11)
    if any(text_l.startswith(b) for b in BANNED_PREFIXES):
        clarity = 4

    factual_accuracy = 20
    for risky in ("proven alien", "100% fake", "nobody knows anything"):
        if risky in text_l:
            factual_accuracy -= 6

    novelty = 18 if style in ("shock", "scale", "mystery") else 15
    if any(ch.isdigit() for ch in hook_text):
        novelty = min(20, novelty + 2)
    if "most people miss" in text_l or "hidden from sight for centuries:" in text_l:
        novelty = max(10, novelty - 6)

    visual_impact = 18
    if any(w in text_l for w in ("beneath", "inside", "miles", "pyramid", "glacier", "space", "ocean", "void", "light", "galaxies")):
        visual_impact = 20

    curiosity = 18
    if any(w in text_l for w in ("hidden", "secret", "sealed", "never", "vanished", "stranger", "unexplained", "empty", "bleeds", "oozes")):
        curiosity = 20

    total = clarity + factual_accuracy + novelty + visual_impact + curiosity
    return {
        "style": style,
        "text": hook_text.strip(),
        "score": total,
        "breakdown": {
            "clarity": clarity,
            "factual_accuracy": factual_accuracy,
            "novelty": novelty,
            "visual_impact": visual_impact,
            "curiosity": curiosity,
        },
    }


def optimize_hook(topic: dict[str, Any]) -> dict[str, Any]:
    """
    Generates and evaluates 5 opening hook candidates for a topic,
    preserving the topic's factual anchor while selecting the highest-scoring opener.
    """
    base_hook = (topic.get("hook") or (topic.get("script") or [[""]])[0][0]).strip()
    title_clean = (topic.get("title") or "").replace("#shorts", "").strip()
    question = (topic.get("engagement_question") or "").strip()

    candidates = [
        ("shock", base_hook),
        ("curiosity", f"Hidden from sight for centuries: {base_hook[0].lower() + base_hook[1:]}" if len(base_hook) > 10 else base_hook),
        ("contradiction", f"Most people miss the real story behind {title_clean.lower()}." if title_clean else base_hook),
        ("scale", base_hook if any(ch.isdigit() for ch in base_hook) else f"Few discoveries compare in sheer scale to {title_clean.lower()}."),
        ("mystery", f"{base_hook.rstrip('.')}—and experts still debate why." if not base_hook.endswith("?") else base_hook),
    ]

    evaluated = [_score_hook_candidate(text, style, topic) for style, text in candidates if text]
    evaluated.sort(key=lambda c: c["score"], reverse=True)
    best = evaluated[0] if evaluated else {"style": "shock", "text": base_hook, "score": 80, "breakdown": {}}

    return {
        "selected_hook": best["text"],
        "selected_style": best["style"],
        "selected_score": best["score"],
        "candidates": evaluated,
        "loop_question": question,
    }
