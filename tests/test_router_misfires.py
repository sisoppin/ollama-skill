"""Integration test. Requires Ollama + nomic-embed-text. Skipped if unavailable."""
import os
import socket
from pathlib import Path

import pytest
import yaml

from skill_router.loader import load_skills
from skill_router.router import pick_skill
from skill_router.ollama_client import embed

HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

def _ollama_up() -> bool:
    try:
        # Try to actually call the embeddings endpoint
        embed("test", host=HOST)
        return True
    except Exception:
        return False

@pytest.mark.skipif(not _ollama_up(), reason="Ollama not reachable")
def test_router_misfires():
    repo = Path(__file__).parent.parent
    skills = load_skills(repo / "skills")
    for s in skills:
        s["embedding"] = embed(s["description"], host=HOST)

    cases = yaml.safe_load((repo / "evals" / "cases" / "_router.yaml").read_text())
    failures = []
    for c in cases:
        q_vec = embed(c["query"], host=HOST)
        picked = pick_skill(q_vec, skills, threshold=0.55)
        got = picked["name"] if picked else None
        if got != c["expected_skill"]:
            failures.append(f"{c['query']!r} → got={got} expected={c['expected_skill']}")

    assert not failures, "\n".join(failures)
