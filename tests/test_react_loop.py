import json
from unittest.mock import patch

from skill_router.react_loop import run, REACT_SCHEMA

def test_react_single_tool_call_then_final():
    """Model: call calculator(2+2) → result 4 → answer 'It is 4'."""
    responses = iter([
        json.dumps({"type": "tool_call", "name": "calculator",
                    "args": {"expression": "2+2"}}),
        json.dumps({"type": "final", "content": "It is 4"}),
    ])
    calls = []
    def fake_chat(**kw):
        calls.append(kw)
        return next(responses)

    with patch("skill_router.react_loop.chat", side_effect=fake_chat):
        out = run(skill={"name": "math_solve", "body": "RULES",
                         "tools": ["calculator"], "examples": []},
                  user_query="what is 2+2",
                  model="llama3.1", host="http://x", max_iter=4)
    assert out == "It is 4"
    assert len(calls) == 2
    # format schema must be passed on each call
    assert calls[0]["format"] == REACT_SCHEMA
    # second call must include the tool result in user/system content somewhere
    assert "4" in (calls[1]["user"] + calls[1]["system"])

def test_react_exhausts_budget_returns_last_text():
    """Model never says 'final' — loop must exit after max_iter and return something."""
    responses = iter([json.dumps({"type": "tool_call", "name": "calculator",
                                   "args": {"expression": "1+1"}})] * 10)
    calls = []
    def fake_chat(**kw):
        calls.append(kw)
        return next(responses)
    with patch("skill_router.react_loop.chat", side_effect=fake_chat):
        out = run(skill={"name": "math_solve", "body": "R",
                         "tools": ["calculator"], "examples": []},
                  user_query="loop", model="m", host="http://x", max_iter=3)
    assert len(calls) == 3, "loop must respect max_iter"
    assert isinstance(out, str) and out, "must return non-empty string (graceful degradation)"

def test_react_unknown_tool_errors_gracefully():
    responses = iter([
        json.dumps({"type": "tool_call", "name": "nonesuch", "args": {}}),
        json.dumps({"type": "final", "content": "gave up"}),
    ])
    with patch("skill_router.react_loop.chat", side_effect=responses):
        out = run(skill={"name": "math_solve", "body": "R",
                         "tools": ["calculator"], "examples": []},
                  user_query="x", model="m", host="http://x", max_iter=3)
    assert out == "gave up"
