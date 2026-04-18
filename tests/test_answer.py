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
