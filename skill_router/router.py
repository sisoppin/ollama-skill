"""Embedding-based skill selection (cosine similarity)."""
from __future__ import annotations
import math

def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0

def pick_skill(query_embedding: list[float], skills: list[dict],
               threshold: float = 0.55) -> dict | None:
    if not skills:
        return None
    scored = [(cosine(query_embedding, s["embedding"]), s) for s in skills]
    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best = scored[0]
    return best if best_score >= threshold else None
