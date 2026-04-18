from pathlib import Path
from skill_router.loader import load_skills

def test_loads_fixture_skill(fixtures_skills_dir):
    skills = load_skills(fixtures_skills_dir)
    assert len(skills) == 1
    s = skills[0]
    assert s["name"] == "email_fixture"
    assert "email draft reply" in s["description"]
    assert s["body"].startswith("# Fixture body.")
    assert s["path"].endswith("SKILL.md")
    assert isinstance(s["tokens"], set)
    assert "email" in s["tokens"]

def test_missing_dir_returns_empty(tmp_path):
    skills = load_skills(tmp_path / "nope")
    assert skills == []

def test_malformed_frontmatter_is_skipped(tmp_path):
    d = tmp_path / "skills" / "bad"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("no frontmatter here\n")
    assert load_skills(tmp_path / "skills") == []

def test_loads_output_schema(tmp_path):
    d = tmp_path / "s" / "x"; d.mkdir(parents=True)
    (d / "SKILL.md").write_text("""---
name: x
description: "y"
output_schema:
  type: object
  required: [a]
  properties:
    a: {type: string}
---
body""")
    skills = load_skills(tmp_path / "s")
    assert skills[0]["output_schema"]["type"] == "object"
    assert skills[0]["tools"] == []
    assert skills[0]["examples"] == []

def test_rejects_both_schema_and_tools(tmp_path):
    d = tmp_path / "s" / "x"; d.mkdir(parents=True)
    (d / "SKILL.md").write_text("""---
name: x
description: "y"
output_schema: {type: object}
tools: [calculator]
---
body""")
    skills = load_skills(tmp_path / "s")
    assert skills == [], "skill with both schema+tools must be rejected"

def test_loads_examples(tmp_path):
    d = tmp_path / "s" / "x"; d.mkdir(parents=True)
    (d / "SKILL.md").write_text("""---
name: x
description: "y"
examples:
  - input: "hello"
    output: "world"
---
body""")
    skills = load_skills(tmp_path / "s")
    assert skills[0]["examples"] == [{"input": "hello", "output": "world"}]
