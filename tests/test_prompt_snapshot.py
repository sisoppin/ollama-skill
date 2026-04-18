"""Behavior-preservation gate for P1 refactor.

For each query, we assert:
  1. The SAME skill is picked as the old monolith would pick.
  2. The system prompt sent to Ollama contains the skill body.
  3. Non-matching queries produce BASE_SYSTEM.
"""
from pathlib import Path
from unittest.mock import patch

from skill_router.answer import answer, BASE_SYSTEM

REPO_SKILLS = Path(__file__).parent.parent / "skills"

SNAPSHOTS = [
    # (query, expected_skill_name_or_none, must_contain_substring)
    ("write an email declining a meeting",     "email_draft", "under 120 words"),
    ("draft a polite email reply to my boss",  "email_draft", "Subject:"),
    ("write a SQL query to find top customers","sql_query",   "LIMIT 100"),
    ("review this code: def add(a,b): return a-b", "code_review", "Must fix"),
    ("what's the weather today",                None,          None),
]

def test_snapshots():
    captured = []
    def fake_chat(*, model, system, user, host, **kw):
        captured.append(system)
        return "stub"

    with patch("skill_router.answer.chat", side_effect=fake_chat):
        for i, (query, _expected_skill, _must_contain) in enumerate(SNAPSHOTS):
            answer(query, REPO_SKILLS, "llama3.1", "http://x", verbose=False)

    assert len(captured) == len(SNAPSHOTS)
    for (query, expected_skill, must_contain), system in zip(SNAPSHOTS, captured):
        if expected_skill is None:
            assert system == BASE_SYSTEM, f"{query!r} should use base prompt"
        else:
            assert f"SKILL: {expected_skill}" in system, f"{query!r}: wrong or no skill"
            assert must_contain in system, f"{query!r}: skill body not injected"
