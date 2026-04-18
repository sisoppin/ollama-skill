"""Skill selection. In P1 this is keyword-overlap; P3 swaps in embeddings."""
from __future__ import annotations

from skill_router.loader import tokenize

def pick_skill(query: str, skills: list[dict], threshold: int = 2) -> dict | None:
    if not skills:
        return None
    q_tokens = tokenize(query)
    scored = [(len(q_tokens & s["tokens"]), s) for s in skills]
    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best = scored[0]
    return best if best_score >= threshold else None
