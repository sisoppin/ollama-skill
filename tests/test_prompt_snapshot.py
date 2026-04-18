"""Behavior-preservation gate for the embedding router refactor.

Mocks `embed` with a crude keyword-to-vector map so the tests are deterministic
and don't need Ollama. The assertions are the same as before:
  1. For each query, the expected skill is picked (or none for the negative case).
  2. The picked skill's body appears in the captured system prompt.
  3. The negative query produces BASE_SYSTEM.
"""
from pathlib import Path
from unittest.mock import patch

from skill_router.answer import answer, BASE_SYSTEM

REPO_SKILLS = Path(__file__).parent.parent / "skills"

SNAPSHOTS = [
    ("write an email declining a meeting",     "email_draft", "under 120 words"),
    ("draft a polite email reply to my boss",  "email_draft", "Subject:"),
    ("write a SQL query to find top customers","sql_query",   "LIMIT 100"),
    ("review this code: def add(a,b): return a-b", "code_review", "Must fix"),
    ("what's the weather today",                None,          None),
]

def test_snapshots():
    captured = []

    def fake_embed(text, **kw):
        # Keyword-to-vector routing. Each keyword maps to a unit vector for its skill.
        # If multiple keywords, take maximum per dimension.
        text_lower = text.lower()
        vecs = {
            "email": (1, 0, 0, 0),
            "draft": (1, 0, 0, 0),
            "message": (1, 0, 0, 0),
            "reply": (1, 0, 0, 0),
            "compose": (1, 0, 0, 0),
            "sql":   (0, 1, 0, 0),
            "query": (0, 1, 0, 0),
            "select": (0, 1, 0, 0),
            "join":  (0, 1, 0, 0),
            "review":(0, 0, 1, 0),
            "code":  (0, 0, 1, 0),
            "audit": (0, 0, 1, 0),
            "critique": (0, 0, 1, 0),
            "math":  (0, 0, 0, 1),
            "arithmetic": (0, 0, 0, 1),
            "calculate": (0, 0, 0, 1),
            "compute": (0, 0, 0, 1),
            "sum":   (0, 0, 0, 1),
            "product": (0, 0, 0, 1),
            "times": (0, 0, 0, 1),
            "divided": (0, 0, 0, 1),
            "percent": (0, 0, 0, 1),
            "evaluate": (0, 0, 0, 1),
        }
        # Use max aggregation per dimension
        v = [0.0, 0.0, 0.0, 0.0]
        found_any = False
        for k, w in vecs.items():
            if k in text_lower:
                v = [max(a, b) for a, b in zip(v, w)]
                found_any = True
        # If no keywords matched, return a near-orthogonal vector to penalize unknown queries
        if not found_any:
            v = [0.0, 0.0, 0.0, 0.0]
        return v

    def fake_chat(*, model, system, user, host, **kw):
        captured.append(system)
        return "stub"

    def fake_react_run(skill, user_query, **kw):
        # For skills with tools, react_run is called instead of chat.
        # Capture the skill body in the same way for consistency.
        from skill_router.answer import SKILL_SYSTEM_TEMPLATE, build_system_prompt
        system = build_system_prompt(skill)
        captured.append(system)
        return "[tool call result]"

    with patch("skill_router.answer.embed", side_effect=fake_embed), \
         patch("skill_router.answer.chat", side_effect=fake_chat), \
         patch("skill_router.answer.react_run", side_effect=fake_react_run):
        for query, _expected_skill, _must_contain in SNAPSHOTS:
            answer(query, REPO_SKILLS, "llama3.1", "http://x",
                   verbose=False, threshold=0.3)

    assert len(captured) == len(SNAPSHOTS)
    for (query, expected_skill, must_contain), system in zip(SNAPSHOTS, captured):
        if expected_skill is None:
            assert system == BASE_SYSTEM, f"{query!r} should use base prompt, got: {system[:80]!r}"
        else:
            assert f"SKILL: {expected_skill}" in system, f"{query!r}: wrong or no skill"
            assert must_contain in system, f"{query!r}: skill body not injected"
