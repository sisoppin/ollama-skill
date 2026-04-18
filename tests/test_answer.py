from pathlib import Path
from unittest.mock import patch

from skill_router.answer import build_system_prompt, answer, BASE_SYSTEM

def test_build_system_prompt_with_skill():
    skill = {"name": "email", "description": "d", "body": "RULES", "path": "p", "tokens": set()}
    sp = build_system_prompt(skill)
    assert "RULES" in sp
    assert "email" in sp

def test_build_system_prompt_without_skill_is_base():
    assert build_system_prompt(None) == BASE_SYSTEM

def test_answer_routes_matching_skill_and_calls_client(fixtures_skills_dir):
    from unittest.mock import patch
    with patch("skill_router.answer.embed", return_value=[1.0, 0, 0, 0]), \
         patch("skill_router.answer.chat", return_value="MOCKED") as m:
        out = answer("draft an email to my boss",
                     skills_dir=fixtures_skills_dir, model="llama3.1",
                     host="http://x", verbose=False, threshold=0.1)
    assert out == "MOCKED"
    call_kwargs = m.call_args.kwargs
    assert "Fixture body" in call_kwargs["system"]

def test_examples_injected_into_system_prompt():
    skill = {"name": "x", "description": "d", "body": "RULES", "path": "p",
             "tokens": set(), "output_schema": None, "tools": [],
             "examples": [{"input": "hi", "output": "ho"}]}
    from skill_router.answer import build_system_prompt
    sp = build_system_prompt(skill)
    assert "## Examples" in sp
    assert "Input: hi" in sp
    assert "Output: ho" in sp

def test_no_examples_section_when_none():
    skill = {"name": "x", "description": "d", "body": "RULES", "path": "p",
             "tokens": set(), "output_schema": None, "tools": [], "examples": []}
    from skill_router.answer import build_system_prompt
    sp = build_system_prompt(skill)
    assert "## Examples" not in sp

def test_answer_passes_format_when_schema_present(fixtures_skills_dir):
    schema = {"type": "object", "properties": {"x": {"type": "string"}}}
    fake_skill = {
        "name": "fx", "description": "d", "body": "R", "path": "p",
        "tokens": {"fx"}, "output_schema": schema, "tools": [], "examples": [],
        "embedding": [1.0, 0, 0, 0],
    }
    from unittest.mock import patch
    with patch("skill_router.answer.load_skills", return_value=[fake_skill]), \
         patch("skill_router.answer.embed", return_value=[1.0, 0, 0, 0]), \
         patch("skill_router.answer.chat", return_value='{"x":"y"}') as m:
        from skill_router.answer import answer
        answer("anything", fixtures_skills_dir, "m", "http://x", verbose=False, threshold=0.1)
    assert m.call_args.kwargs["format"] == schema

def test_answer_uses_react_loop_when_skill_has_tools(fixtures_skills_dir):
    fake_skill = {
        "name": "math_solve", "description": "d", "body": "R", "path": "p",
        "tokens": set(), "output_schema": None, "tools": ["calculator"],
        "examples": [], "embedding": [1.0, 0, 0, 0],
    }
    from unittest.mock import patch
    with patch("skill_router.answer.load_skills", return_value=[fake_skill]), \
         patch("skill_router.answer.embed", return_value=[1.0, 0, 0, 0]), \
         patch("skill_router.answer.react_run", return_value="REACT_ANSWER") as m:
        from skill_router.answer import answer
        out = answer("2+2", fixtures_skills_dir, "m", "http://x",
                     verbose=False, threshold=0.1)
    assert out == "REACT_ANSWER"
    m.assert_called_once()
