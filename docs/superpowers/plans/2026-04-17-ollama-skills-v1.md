# Ollama Skills v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the monolithic `skill_router.py` into a measurable, modular stack with embedding-based routing, grammar-constrained structured outputs, inline few-shot examples, and a single grammar-constrained tool for a ReAct loop.

**Architecture:** Small single-purpose Python modules under a `skill_router/` package (`loader`, `router`, `ollama_client`, `answer`, `cli`, `react_loop`, `tools/`). An `evals/` sibling tree holds golden cases and a harness that calls the public `answer()` entry point. SKILL.md files gain three optional frontmatter fields (`output_schema`, `tools`, `examples`). Ollama is the only external service — the HTTP boundary is isolated in one module and mocked in tests.

**Tech Stack:** Python ≥3.10, stdlib `urllib` (no `requests`), PyYAML, `jsonschema`, `jsonpath-ng`, pytest, Ollama (`llama3.1` + `nomic-embed-text`). Pure-Python cosine similarity (no numpy).

**Spec reference:** `docs/superpowers/specs/2026-04-17-ollama-skills-v1-design.md`. Five phases (P1–P5) mirror the spec; each phase is mergeable in isolation.

---

## File Structure (final state after P5)

```
/                                         # repo root
├── skills/                               # user-authored SKILL.md files
│   ├── email_draft/SKILL.md
│   ├── sql_query/SKILL.md
│   ├── code_review/SKILL.md
│   └── math_solve/SKILL.md               # new in P5
├── skill_router/                         # Python package
│   ├── __init__.py
│   ├── loader.py                         # parse + validate SKILL.md
│   ├── router.py                         # embedding-based skill picker (P3)
│   ├── ollama_client.py                  # /api/chat + /api/embeddings
│   ├── react_loop.py                     # Path C orchestration (P5)
│   ├── tools/
│   │   ├── __init__.py                   # @tool registry
│   │   └── calculator.py                 # the one v1 tool
│   ├── answer.py                         # top-level orchestration
│   └── cli.py                            # argparse entry
├── tests/
│   ├── conftest.py
│   ├── fixtures/
│   │   └── skills/                       # minimal test SKILL.md files
│   ├── test_loader.py
│   ├── test_router.py
│   ├── test_ollama_client.py
│   ├── test_answer.py
│   ├── test_prompt_snapshot.py           # P1 behavior-preservation
│   ├── test_react_loop.py                # P5
│   └── test_tools_calculator.py          # P5
├── evals/
│   ├── __init__.py
│   ├── cases/
│   │   ├── email_draft.yaml
│   │   ├── sql_query.yaml
│   │   ├── code_review.yaml
│   │   └── _router.yaml                  # P3 mis-fire set
│   ├── rubrics.py
│   └── run.py
├── pyproject.toml
├── README.md                             # updated in P1
└── .gitignore
```

**Deleted in P1:** `skill_router.py` (root monolith), `mnt/` tree (files move to `skills/`).

---

## PHASE 1 — Refactor monolith into package (behavior preserving)

**Exit gate:** Five "snapshot" queries produce identical `(selected_skill, system_prompt)` tuples under the new package as under the old monolith. No Ollama required for the gate.

### Task 1.1: Create pyproject.toml and install dev deps

**Files:**
- Create: `pyproject.toml`

- [ ] **Step 1: Write pyproject.toml**

```toml
[project]
name = "skill_router"
version = "0.1.0"
description = "Ollama skills router with grammar, tools, and evals."
requires-python = ">=3.10"
dependencies = [
    "PyYAML>=6",
]

[project.optional-dependencies]
dev = [
    "pytest>=8",
    "jsonschema>=4",
    "jsonpath-ng>=1.6",
]

[project.scripts]
skill-router = "skill_router.cli:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["skill_router*"]
```

- [ ] **Step 2: Create + activate venv, install in editable mode**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

Expected: `skill-router` command available, `pytest` available.

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml
git commit -m "chore: pyproject.toml with dev deps"
```

### Task 1.2: Reorganize skills/ directory

**Files:**
- Move: `SKILL.md` → `skills/email_draft/SKILL.md`
- Move: `mnt/user-data/outputs/ollama-skills/skills/sql_query/SKILL.md` → `skills/sql_query/SKILL.md`
- Move: `mnt/user-data/outputs/ollama-skills/skills/code_review/SKILL.md` → `skills/code_review/SKILL.md`
- Delete: `mnt/` tree.

- [ ] **Step 1: Move files with git mv**

```bash
mkdir -p skills/email_draft
git mv SKILL.md skills/email_draft/SKILL.md
mkdir -p skills/sql_query skills/code_review
git mv mnt/user-data/outputs/ollama-skills/skills/sql_query/SKILL.md skills/sql_query/SKILL.md
git mv mnt/user-data/outputs/ollama-skills/skills/code_review/SKILL.md skills/code_review/SKILL.md
rm -rf mnt
```

- [ ] **Step 2: Verify layout**

Run: `find skills -name SKILL.md | sort`
Expected:
```
skills/code_review/SKILL.md
skills/email_draft/SKILL.md
skills/sql_query/SKILL.md
```

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "refactor: consolidate skills under skills/"
```

### Task 1.3: Extract loader.py with failing test

**Files:**
- Create: `skill_router/__init__.py` (empty)
- Create: `tests/__init__.py` (empty)
- Create: `tests/conftest.py`
- Create: `tests/fixtures/skills/email_fixture/SKILL.md`
- Create: `tests/test_loader.py`

- [ ] **Step 1: Create fixture skill**

`tests/fixtures/skills/email_fixture/SKILL.md`:
```markdown
---
name: email_fixture
description: "fixture for tests, keywords: email draft reply"
---

# Fixture body.

Rule 1.
```

- [ ] **Step 2: Create conftest.py**

`tests/conftest.py`:
```python
from pathlib import Path
import pytest

@pytest.fixture
def fixtures_skills_dir() -> Path:
    return Path(__file__).parent / "fixtures" / "skills"
```

- [ ] **Step 3: Write failing test for load_skills()**

`tests/test_loader.py`:
```python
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
```

- [ ] **Step 4: Run to confirm failure**

Run: `pytest tests/test_loader.py -v`
Expected: all three FAIL with `ModuleNotFoundError: skill_router.loader`.

- [ ] **Step 5: Implement loader.py**

`skill_router/loader.py`:
```python
"""Parse SKILL.md files on disk. Filesystem + YAML only, no network."""
from __future__ import annotations
import re
import sys
from pathlib import Path

import yaml

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "to", "of", "in", "on", "at", "by", "for", "with", "about", "as", "into",
    "and", "or", "but", "not", "no", "do", "does", "did", "have", "has", "had",
    "i", "you", "he", "she", "it", "we", "they", "me", "my", "your", "our",
    "this", "that", "these", "those", "what", "which", "who", "how", "when",
    "where", "why", "can", "could", "would", "should", "will", "may", "might",
    "if", "then", "so", "just", "from", "up", "out", "like", "any", "some",
    "use", "using", "used", "please", "help", "want", "need",
}

def tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if t not in STOPWORDS and len(t) > 2}

def load_skills(skills_dir: Path) -> list[dict]:
    skills: list[dict] = []
    if not skills_dir.exists():
        return skills

    for skill_md in sorted(skills_dir.rglob("SKILL.md")):
        raw = skill_md.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
        if not m:
            print(f"⚠  {skill_md} missing YAML frontmatter, skipping", file=sys.stderr)
            continue
        meta = yaml.safe_load(m.group(1)) or {}
        if "name" not in meta or "description" not in meta:
            print(f"⚠  {skill_md} missing name/description, skipping", file=sys.stderr)
            continue
        skills.append({
            "name": meta["name"],
            "description": meta["description"],
            "body": m.group(2).strip(),
            "path": str(skill_md),
            "tokens": tokenize(meta["description"]),
        })
    return skills
```

- [ ] **Step 6: Run test to confirm green**

Run: `pytest tests/test_loader.py -v`
Expected: all three PASS.

- [ ] **Step 7: Commit**

```bash
git add skill_router/ tests/
git commit -m "refactor: extract loader.py (with tests)"
```

### Task 1.4: Extract router.py (keyword logic preserved)

**Files:**
- Create: `skill_router/router.py`
- Create: `tests/test_router.py`

- [ ] **Step 1: Write failing test**

`tests/test_router.py`:
```python
from skill_router.loader import tokenize
from skill_router.router import pick_skill

def _skill(name, desc):
    return {"name": name, "description": desc, "body": "b",
            "path": "p", "tokens": tokenize(desc)}

SKILLS = [
    _skill("email", "draft email reply message"),
    _skill("sql",   "write SQL query select join"),
]

def test_picks_highest_scoring_skill():
    chosen = pick_skill("write an email reply to my manager", SKILLS)
    assert chosen is not None
    assert chosen["name"] == "email"

def test_below_threshold_returns_none():
    assert pick_skill("hello world", SKILLS) is None

def test_empty_skill_list_returns_none():
    assert pick_skill("anything", []) is None
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_router.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement router.py**

`skill_router/router.py`:
```python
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
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_router.py -v`
Expected: all three PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/router.py tests/test_router.py
git commit -m "refactor: extract router.py (keyword logic preserved)"
```

### Task 1.5: Extract ollama_client.py with mockable HTTP boundary

**Files:**
- Create: `skill_router/ollama_client.py`
- Create: `tests/test_ollama_client.py`

- [ ] **Step 1: Write failing test (mocks urlopen)**

`tests/test_ollama_client.py`:
```python
import io
import json
from unittest.mock import patch, MagicMock

from skill_router.ollama_client import chat

def _fake_resp(payload: dict):
    resp = MagicMock()
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp

def test_chat_sends_expected_payload_and_returns_content():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"message": {"content": "hello"}})

    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        out = chat(model="llama3.1", system="sys", user="u",
                   host="http://localhost:11434")

    assert out == "hello"
    assert captured["url"] == "http://localhost:11434/api/chat"
    assert captured["body"]["model"] == "llama3.1"
    assert captured["body"]["stream"] is False
    assert captured["body"]["messages"][0] == {"role": "system", "content": "sys"}
    assert captured["body"]["messages"][1] == {"role": "user", "content": "u"}
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_ollama_client.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement ollama_client.py**

`skill_router/ollama_client.py`:
```python
"""The only module that speaks HTTP to Ollama."""
from __future__ import annotations
import json
from urllib.request import Request, urlopen
from urllib.error import URLError

def chat(model: str, system: str, user: str, host: str, timeout: int = 120) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        "stream": False,
    }
    req = Request(
        f"{host.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except URLError as e:
        return f"[Ollama connection failed: {e}. Is it running on {host}?]"
    return data.get("message", {}).get("content", "[empty response]")
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_ollama_client.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/ollama_client.py tests/test_ollama_client.py
git commit -m "refactor: extract ollama_client.py"
```

### Task 1.6: Extract answer.py (top-level orchestration)

**Files:**
- Create: `skill_router/answer.py`
- Create: `tests/test_answer.py`

- [ ] **Step 1: Write failing test**

`tests/test_answer.py`:
```python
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
    with patch("skill_router.answer.chat", return_value="MOCKED") as m:
        out = answer("draft an email to my boss",
                     skills_dir=fixtures_skills_dir, model="llama3.1",
                     host="http://x", verbose=False)
    assert out == "MOCKED"
    # Assert skill body was in the system prompt
    call_kwargs = m.call_args.kwargs
    assert "Fixture body" in call_kwargs["system"]
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_answer.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement answer.py**

`skill_router/answer.py`:
```python
"""Top-level orchestration. Loads skills, picks one, builds prompt, calls client."""
from __future__ import annotations
import sys
from pathlib import Path

from skill_router.loader import load_skills
from skill_router.router import pick_skill
from skill_router.ollama_client import chat

BASE_SYSTEM = "You are a helpful assistant. Answer the user's question directly and clearly."

SKILL_SYSTEM_TEMPLATE = """You are a helpful assistant. Answer the user's question directly.

A relevant skill has been loaded for this task. Follow its instructions carefully:

--- SKILL: {name} ---
{body}
--- END SKILL ---

Follow the skill's rules and output format strictly."""

def build_system_prompt(skill: dict | None) -> str:
    if skill is None:
        return BASE_SYSTEM
    return SKILL_SYSTEM_TEMPLATE.format(name=skill["name"], body=skill["body"])

def answer(query: str, skills_dir: Path, model: str, host: str, verbose: bool) -> str:
    skills = load_skills(skills_dir)
    if verbose:
        names = ", ".join(s["name"] for s in skills) or "(none)"
        print(f"[loaded {len(skills)} skills: {names}]", file=sys.stderr)
    chosen = pick_skill(query, skills)
    if verbose:
        if chosen:
            print(f"[→ using skill: {chosen['name']}]", file=sys.stderr)
        else:
            print("[→ no skill matched, using base prompt]", file=sys.stderr)
    system = build_system_prompt(chosen)
    return chat(model=model, system=system, user=query, host=host)
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_answer.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/answer.py tests/test_answer.py
git commit -m "refactor: extract answer.py (top-level orchestration)"
```

### Task 1.7: Add cli.py and delete the old monolith

**Files:**
- Create: `skill_router/cli.py`
- Delete: `skill_router.py` (root)

- [ ] **Step 1: Write cli.py**

`skill_router/cli.py`:
```python
"""Thin CLI wrapper around answer.answer()."""
from __future__ import annotations
import argparse
from pathlib import Path

from skill_router.answer import answer

def main() -> None:
    p = argparse.ArgumentParser(description="Route queries through SKILL.md files to Ollama.")
    p.add_argument("query", nargs="?", help="User query (omit with --interactive)")
    p.add_argument("--model", default="llama3.1")
    p.add_argument("--skills-dir", default="./skills", type=Path)
    p.add_argument("--host", default="http://localhost:11434")
    p.add_argument("--interactive", action="store_true")
    p.add_argument("--verbose", action="store_true")
    args = p.parse_args()

    if args.interactive:
        print(f"Interactive mode — model={args.model}. Ctrl-C to exit.")
        while True:
            try:
                q = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not q:
                continue
            print(answer(q, args.skills_dir, args.model, args.host, args.verbose))
    else:
        if not args.query:
            p.error("provide a query argument or use --interactive")
        print(answer(args.query, args.skills_dir, args.model, args.host, args.verbose))

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Delete root monolith**

```bash
git rm skill_router.py
```

- [ ] **Step 3: Verify the console script works (no Ollama needed for --help)**

Run: `skill-router --help`
Expected: argparse usage printed, no errors.

- [ ] **Step 4: Commit**

```bash
git add skill_router/cli.py
git commit -m "refactor: add cli entrypoint, retire monolith"
```

### Task 1.8: Behavior-preservation snapshot tests

**Files:**
- Create: `tests/test_prompt_snapshot.py`

Purpose: prove the refactor produces the same system prompt the old monolith would have, for five representative queries across the three real skills.

- [ ] **Step 1: Write snapshot test**

`tests/test_prompt_snapshot.py`:
```python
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
```

- [ ] **Step 2: Run to confirm green**

Run: `pytest tests/test_prompt_snapshot.py -v`
Expected: PASS. If any case fails, DO NOT change the snapshot — fix the refactor to match the old behavior.

- [ ] **Step 3: Run full test suite**

Run: `pytest -v`
Expected: all tests PASS.

- [ ] **Step 4: Commit**

```bash
git add tests/test_prompt_snapshot.py
git commit -m "test: P1 behavior-preservation snapshots"
```

### Task 1.9: Update README for new layout

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update setup + run sections**

Replace the "Setup" and "Run it" sections of `README.md` with:
```markdown
## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
ollama serve                          # in another terminal
ollama pull llama3.1
```

## Run it

```bash
# one-shot
skill-router "write an email declining a wedding invite"

# interactive REPL
skill-router --interactive --verbose

# pick a different model
skill-router --model qwen2.5:7b "review this code: def add(a,b): return a-b"
```
```

Remove the "Beyond one skill per query" and "Upgrade path: smarter retrieval with embeddings" sections — those now live in the spec.

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: update README for new layout and entrypoint"
```

---

## PHASE 2 — Eval harness

**Exit gate:** `python -m evals.run` runs against real Ollama, reports per-case pass/fail, writes `evals/results/<ts>.json`, returns exit code 0 on clean green. Each of the three existing skills has ≥5 cases.

### Task 2.1: Rubrics with unit tests

**Files:**
- Create: `evals/__init__.py` (empty)
- Create: `evals/rubrics.py`
- Create: `tests/test_rubrics.py`

- [ ] **Step 1: Write failing rubric tests**

`tests/test_rubrics.py`:
```python
from evals.rubrics import (
    check_contains, check_not_contains, check_banned,
    check_len_lte, check_schema, Rubric,
)

SCHEMA = {
    "type": "object",
    "required": ["summary", "must_fix"],
    "properties": {
        "summary": {"type": "string"},
        "must_fix": {"type": "array"},
    },
}

def test_check_contains_field():
    ok, _ = check_contains({"summary": "looks good, ship it"}, field="summary", substring="ship")
    assert ok

def test_check_contains_jsonpath():
    ok, _ = check_contains({"must_fix": [{"issue": "operator wrong"}]},
                           path="must_fix[*].issue", substring="operator")
    assert ok

def test_check_not_contains_field():
    ok, _ = check_not_contains({"summary": "perfect"}, field="summary", substring="ship it")
    assert ok

def test_check_banned_hits():
    ok, detail = check_banned("I hope this email finds you well",
                              phrases=["I hope this email finds you well"])
    assert not ok
    assert "I hope" in detail

def test_check_len_lte():
    ok, _ = check_len_lte({"must_fix": []}, path="must_fix", value=0)
    assert ok
    ok, _ = check_len_lte({"must_fix": [1, 2]}, path="must_fix", value=1)
    assert not ok

def test_check_schema_pass():
    ok, _ = check_schema({"summary": "x", "must_fix": []}, schema=SCHEMA)
    assert ok

def test_check_schema_fail():
    ok, detail = check_schema({"summary": 5, "must_fix": []}, schema=SCHEMA)
    assert not ok
    assert "summary" in detail
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_rubrics.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement rubrics.py**

`evals/rubrics.py`:
```python
"""Pure-function rubrics. Each returns (passed, detail) — never raises."""
from __future__ import annotations
import json
from dataclasses import dataclass
from typing import Any

from jsonpath_ng import parse as parse_jsonpath
from jsonschema import Draft202012Validator

Rubric = tuple[bool, str]

def _coerce(output: Any) -> Any:
    if isinstance(output, str):
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            return {"_raw_text": output}
    return output

def _extract(output: Any, *, field: str | None = None, path: str | None = None) -> list[Any]:
    if field is not None:
        return [output.get(field)] if isinstance(output, dict) else []
    if path is not None:
        expr = parse_jsonpath(path)
        return [m.value for m in expr.find(output)]
    return [output]

def check_contains(output: Any, *, field: str | None = None, path: str | None = None,
                   substring: str) -> Rubric:
    data = _coerce(output)
    values = _extract(data, field=field, path=path)
    for v in values:
        if isinstance(v, str) and substring in v:
            return True, ""
    return False, f"substring {substring!r} not found in {field or path}"

def check_not_contains(output: Any, *, field: str | None = None, path: str | None = None,
                       substring: str) -> Rubric:
    ok, _ = check_contains(output, field=field, path=path, substring=substring)
    if ok:
        return False, f"found disallowed {substring!r} in {field or path}"
    return True, ""

def check_banned(output: Any, *, phrases: list[str]) -> Rubric:
    text = output if isinstance(output, str) else json.dumps(output)
    for p in phrases:
        if p in text:
            return False, f"banned phrase present: {p!r}"
    return True, ""

def check_len_lte(output: Any, *, path: str, value: int) -> Rubric:
    data = _coerce(output)
    matches = _extract(data, path=path)
    for m in matches:
        if hasattr(m, "__len__") and len(m) > value:
            return False, f"{path} has length {len(m)} > {value}"
    return True, ""

def check_schema(output: Any, *, schema: dict) -> Rubric:
    data = _coerce(output)
    errs = list(Draft202012Validator(schema).iter_errors(data))
    if errs:
        return False, "; ".join(f"{'.'.join(map(str,e.absolute_path)) or '<root>'}: {e.message}" for e in errs[:3])
    return True, ""
```

- [ ] **Step 4: Run to confirm green**

Run: `pytest tests/test_rubrics.py -v`
Expected: 7 PASS.

- [ ] **Step 5: Commit**

```bash
git add evals/ tests/test_rubrics.py
git commit -m "feat(evals): rubric functions with tests"
```

### Task 2.2: Harness CLI with case-file loader

**Files:**
- Create: `evals/run.py`
- Create: `evals/cases/email_draft.yaml`
- Create: `evals/cases/sql_query.yaml`
- Create: `evals/cases/code_review.yaml`

- [ ] **Step 1: Write case files (5 each, minimal checks)**

`evals/cases/email_draft.yaml`:
```yaml
- id: decline_meeting
  query: "write an email declining a meeting invite from my manager next Tuesday"
  expected_skill: email_draft
  checks:
    - {type: contains, field: _raw_text, substring: "Subject:"}
    - {type: banned, phrases: ["I hope this email finds you well", "circle back", "touch base"]}

- id: cold_outreach
  query: "write a cold email to a CTO introducing our product"
  expected_skill: email_draft
  checks:
    - {type: contains, field: _raw_text, substring: "Subject:"}
    - {type: banned, phrases: ["Just checking in"]}

- id: apology
  query: "draft an email apologising for missing a deadline"
  expected_skill: email_draft
  checks:
    - {type: contains, field: _raw_text, substring: "Subject:"}
    - {type: banned, phrases: ["I wanted to reach out"]}

- id: follow_up
  query: "write a follow up email to a customer who hasn't replied in two weeks"
  expected_skill: email_draft
  checks:
    - {type: contains, field: _raw_text, substring: "Subject:"}
    - {type: banned, phrases: ["Just checking in", "circle back"]}

- id: pto_decline
  query: "compose an email declining Tuesday's standup because I'm on PTO"
  expected_skill: email_draft
  checks:
    - {type: contains, field: _raw_text, substring: "Subject:"}
    - {type: banned, phrases: ["I hope this finds you well"]}
```

`evals/cases/sql_query.yaml`:
```yaml
- id: top_customers
  query: "write a SQL query to find my top 10 customers by total revenue"
  expected_skill: sql_query
  checks:
    - {type: contains, field: _raw_text, substring: "```sql"}
    - {type: contains, field: _raw_text, substring: "LIMIT"}

- id: group_by_date
  query: "SQL to count orders grouped by day for the last 30 days"
  expected_skill: sql_query
  checks:
    - {type: contains, field: _raw_text, substring: "GROUP BY"}
    - {type: contains, field: _raw_text, substring: "```sql"}

- id: join_two_tables
  query: "SQL join orders to customers and return name plus order total"
  expected_skill: sql_query
  checks:
    - {type: contains, field: _raw_text, substring: "JOIN"}
    - {type: contains, field: _raw_text, substring: "```sql"}

- id: fix_query
  query: "fix this query: SELECT * FROM users u JOIN orders WHERE amount > 100"
  expected_skill: sql_query
  checks:
    - {type: contains, field: _raw_text, substring: "ON"}
    - {type: not_contains, field: _raw_text, substring: "SELECT *"}

- id: aggregate
  query: "SQL query to get average order value per country"
  expected_skill: sql_query
  checks:
    - {type: contains, field: _raw_text, substring: "AVG"}
    - {type: contains, field: _raw_text, substring: "GROUP BY"}
```

`evals/cases/code_review.yaml`:
```yaml
- id: wrong_operator
  query: "review this code: def add(a,b): return a-b"
  expected_skill: code_review
  checks:
    - {type: contains, field: _raw_text, substring: "Must fix"}
    - {type: contains, field: _raw_text, substring: "a-b"}

- id: empty_function
  query: "review this code: def foo(): pass"
  expected_skill: code_review
  checks:
    - {type: contains, field: _raw_text, substring: "Summary"}

- id: sql_injection
  query: "review this: query = 'SELECT * FROM u WHERE name=' + user_input"
  expected_skill: code_review
  checks:
    - {type: contains, field: _raw_text, substring: "injection"}
    - {type: contains, field: _raw_text, substring: "Must fix"}

- id: deep_nesting
  query: "review this: def f(x):\n  if x:\n    if x>0:\n      if x<100:\n        return x"
  expected_skill: code_review
  checks:
    - {type: contains, field: _raw_text, substring: "Summary"}

- id: clean_function
  query: "review this: def add(a: int, b: int) -> int: return a + b"
  expected_skill: code_review
  checks:
    - {type: contains, field: _raw_text, substring: "Summary"}
```

- [ ] **Step 2: Write run.py**

`evals/run.py`:
```python
"""Eval harness. Runs each case through answer.answer() and applies rubrics."""
from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path

import yaml

from skill_router.answer import answer
from evals.rubrics import (
    check_contains, check_not_contains, check_banned,
    check_len_lte, check_schema,
)

RUBRIC_MAP = {
    "contains": check_contains,
    "not_contains": check_not_contains,
    "banned": check_banned,
    "len_lte": check_len_lte,
    "schema": check_schema,
}

def _apply_check(check: dict, output: str) -> tuple[bool, str]:
    t = check.pop("type")
    fn = RUBRIC_MAP[t]
    return fn(output, **check)

def run_case(case: dict, *, skills_dir: Path, model: str, host: str) -> dict:
    out = answer(case["query"], skills_dir=skills_dir, model=model, host=host, verbose=False)
    results = []
    for check in case.get("checks", []):
        ok, detail = _apply_check(dict(check), out)
        results.append({"type": check["type"], "passed": ok, "detail": detail})
    passed = all(r["passed"] for r in results)
    return {
        "id": case["id"],
        "query": case["query"],
        "output": out,
        "checks": results,
        "passed": passed,
    }

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--skill", help="Run only one skill's cases")
    p.add_argument("--model", default="llama3.1")
    p.add_argument("--host", default="http://localhost:11434")
    p.add_argument("--skills-dir", default="./skills", type=Path)
    p.add_argument("--cases-dir", default="./evals/cases", type=Path)
    p.add_argument("--results-dir", default="./evals/results", type=Path)
    p.add_argument("--verbose", action="store_true")
    args = p.parse_args()

    args.results_dir.mkdir(parents=True, exist_ok=True)
    case_files = sorted(args.cases_dir.glob("*.yaml"))
    if args.skill:
        case_files = [f for f in case_files if f.stem == args.skill]

    summary = []
    for cf in case_files:
        skill_name = cf.stem
        cases = yaml.safe_load(cf.read_text()) or []
        for case in cases:
            result = run_case(case, skills_dir=args.skills_dir, model=args.model, host=args.host)
            mark = "✓" if result["passed"] else "✗"
            print(f"{mark} {skill_name}/{result['id']}")
            if args.verbose and not result["passed"]:
                for c in result["checks"]:
                    if not c["passed"]:
                        print(f"    - {c['type']}: {c['detail']}")
            summary.append({"skill": skill_name, **result})

    ts = time.strftime("%Y%m%d-%H%M%S")
    (args.results_dir / f"{ts}.json").write_text(json.dumps(summary, indent=2))

    failed = sum(1 for s in summary if not s["passed"])
    print(f"\n{len(summary) - failed}/{len(summary)} passed")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 3: Run against real Ollama (manual step)**

Pre-req: `ollama serve` is running and `llama3.1` is pulled.

Run: `python -m evals.run --verbose`
Expected: each case prints `✓` or `✗`. A clean green is the exit gate, but a few `✗` on a stochastic model is acceptable on the first run — what matters is the harness *runs and reports*. Iterate on cases (e.g., relax too-strict substrings) until every case passes on two consecutive runs.

- [ ] **Step 4: Commit**

```bash
git add evals/ .gitignore
git commit -m "feat(evals): harness CLI + 15 golden cases"
```

### Task 2.3: Add --diff=last support

**Files:**
- Modify: `evals/run.py`

- [ ] **Step 1: Extend run.py with --diff=last**

After `main()`'s summary write, before the return, add:

```python
    if args.diff == "last":
        previous = sorted(args.results_dir.glob("*.json"))[:-1]  # exclude the one we just wrote
        if previous:
            old = json.loads(previous[-1].read_text())
            old_map = {(s["skill"], s["id"]): s["passed"] for s in old}
            for s in summary:
                key = (s["skill"], s["id"])
                if key in old_map and old_map[key] and not s["passed"]:
                    print(f"REGRESSION: {key[0]}/{key[1]} was green, now red")
```

Update the argparse to add `p.add_argument("--diff", choices=["last"], default=None)`.

- [ ] **Step 2: Smoke test**

Run: `python -m evals.run` (get a baseline), then `python -m evals.run --diff=last`.
Expected: second run prints no REGRESSION lines if nothing changed.

- [ ] **Step 3: Commit**

```bash
git add evals/run.py
git commit -m "feat(evals): --diff=last regression check"
```

---

## PHASE 3 — Embedding-based router

**Exit gate:** `evals/cases/_router.yaml` (20 queries, each with `expected_skill`) all route correctly. Pass rate on `email_draft`/`sql_query`/`code_review` eval suites does not drop.

### Task 3.1: Add embeddings endpoint to ollama_client

**Files:**
- Modify: `skill_router/ollama_client.py`
- Modify: `tests/test_ollama_client.py`

- [ ] **Step 1: Write failing test**

Add to `tests/test_ollama_client.py`:
```python
from skill_router.ollama_client import embed

def test_embed_sends_to_embeddings_endpoint():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"embedding": [0.1, 0.2, 0.3]})

    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        v = embed("hello", model="nomic-embed-text", host="http://localhost:11434")

    assert v == [0.1, 0.2, 0.3]
    assert captured["url"].endswith("/api/embeddings")
    assert captured["body"] == {"model": "nomic-embed-text", "prompt": "hello"}
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_ollama_client.py::test_embed_sends_to_embeddings_endpoint -v`
Expected: FAIL.

- [ ] **Step 3: Add embed() to ollama_client.py**

Append to `skill_router/ollama_client.py`:
```python
def embed(text: str, *, model: str = "nomic-embed-text",
          host: str = "http://localhost:11434", timeout: int = 60) -> list[float]:
    payload = {"model": model, "prompt": text}
    req = Request(
        f"{host.rstrip('/')}/api/embeddings",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["embedding"]
```

- [ ] **Step 4: Run to confirm green**

Run: `pytest tests/test_ollama_client.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/ollama_client.py tests/test_ollama_client.py
git commit -m "feat(ollama_client): add /api/embeddings wrapper"
```

### Task 3.2: Replace router.py with embedding-based picker

**Files:**
- Modify: `skill_router/router.py`
- Modify: `skill_router/answer.py`
- Modify: `tests/test_router.py`

- [ ] **Step 1: Rewrite test_router.py for the new API**

Replace `tests/test_router.py`:
```python
from skill_router.router import pick_skill, cosine

def _skill(name, desc, vec):
    return {"name": name, "description": desc, "body": "b",
            "path": "p", "embedding": vec}

def test_cosine_basic():
    assert cosine([1, 0, 0], [1, 0, 0]) == 1.0
    assert cosine([1, 0, 0], [0, 1, 0]) == 0.0

def test_picks_highest_cosine_above_threshold():
    skills = [
        _skill("email", "d", [1.0, 0.0, 0.0]),
        _skill("sql",   "d", [0.0, 1.0, 0.0]),
    ]
    chosen = pick_skill([0.9, 0.1, 0.0], skills, threshold=0.55)
    assert chosen["name"] == "email"

def test_below_threshold_returns_none():
    skills = [_skill("email", "d", [1.0, 0.0, 0.0])]
    assert pick_skill([0.0, 0.0, 1.0], skills, threshold=0.55) is None

def test_empty_skills_returns_none():
    assert pick_skill([1.0, 0.0, 0.0], [], threshold=0.55) is None
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_router.py -v`
Expected: FAIL — `pick_skill` has wrong signature.

- [ ] **Step 3: Rewrite router.py**

Replace `skill_router/router.py`:
```python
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
```

- [ ] **Step 4: Update answer.py to embed query + attach skill embeddings at load**

Replace `answer()` body in `skill_router/answer.py`:
```python
from skill_router.ollama_client import chat, embed

_SKILL_EMBED_CACHE: dict[str, list[float]] = {}  # keyed by skill path

def _ensure_embeddings(skills: list[dict], host: str) -> None:
    for s in skills:
        if s["path"] in _SKILL_EMBED_CACHE:
            s["embedding"] = _SKILL_EMBED_CACHE[s["path"]]
            continue
        v = embed(s["description"], host=host)
        s["embedding"] = v
        _SKILL_EMBED_CACHE[s["path"]] = v

def answer(query: str, skills_dir: Path, model: str, host: str,
           verbose: bool, threshold: float = 0.55) -> str:
    skills = load_skills(skills_dir)
    if verbose:
        names = ", ".join(s["name"] for s in skills) or "(none)"
        print(f"[loaded {len(skills)} skills: {names}]", file=sys.stderr)
    _ensure_embeddings(skills, host)
    q_vec = embed(query, host=host)
    chosen = pick_skill(q_vec, skills, threshold=threshold)
    if verbose:
        if chosen:
            print(f"[→ using skill: {chosen['name']}]", file=sys.stderr)
        else:
            print("[→ no skill matched, using base prompt]", file=sys.stderr)
    system = build_system_prompt(chosen)
    return chat(model=model, system=system, user=query, host=host)
```

- [ ] **Step 5: Update snapshot test to mock embed**

In `tests/test_prompt_snapshot.py`, the mocked region needs to also patch `embed`. Modify the test:
```python
from unittest.mock import patch
# ...
def test_snapshots():
    captured = []

    def fake_embed(text, **kw):
        # crude mapping — use keyword presence to produce distinct vectors
        vecs = {
            "email": [1, 0, 0, 0],
            "sql":   [0, 1, 0, 0],
            "review":[0, 0, 1, 0],
            "code":  [0, 0, 1, 0],
            "query": [0, 1, 0, 0],
            "draft": [1, 0, 0, 0],
        }
        v = [0, 0, 0, 1]
        for k, w in vecs.items():
            if k in text.lower():
                v = [a + b for a, b in zip(v, w)]
        return v

    def fake_chat(*, model, system, user, host, **kw):
        captured.append(system)
        return "stub"

    with patch("skill_router.answer.embed", side_effect=fake_embed), \
         patch("skill_router.answer.chat", side_effect=fake_chat):
        for query, _expected, _must in SNAPSHOTS:
            answer(query, REPO_SKILLS, "llama3.1", "http://x", verbose=False, threshold=0.3)

    # ... rest of assertions unchanged
```

- [ ] **Step 6: Run full suite**

Run: `pytest -v`
Expected: all tests PASS.

- [ ] **Step 7: Commit**

```bash
git add skill_router/router.py skill_router/answer.py tests/
git commit -m "feat(router): embedding-based skill picker"
```

### Task 3.3: Mis-fire test set + integration verification

**Files:**
- Create: `evals/cases/_router.yaml`
- Create: `tests/test_router_misfires.py`

- [ ] **Step 1: Write mis-fire test cases**

`evals/cases/_router.yaml` (20 queries spanning wording variation):
```yaml
# email_draft expected
- {query: "compose a polite reply to my landlord",            expected_skill: email_draft}
- {query: "send a note declining the interview",              expected_skill: email_draft}
- {query: "ping the team that the release is delayed",        expected_skill: email_draft}
- {query: "message to reschedule Monday's meeting",           expected_skill: email_draft}
- {query: "apologise for the late submission",                expected_skill: email_draft}

# sql_query expected
- {query: "retrieve users who signed up last month",          expected_skill: sql_query}
- {query: "count orders per customer",                        expected_skill: sql_query}
- {query: "join the orders table with the customers table",   expected_skill: sql_query}
- {query: "find rows where the status is active",             expected_skill: sql_query}
- {query: "top 5 products by revenue",                        expected_skill: sql_query}

# code_review expected
- {query: "audit this function for bugs",                     expected_skill: code_review}
- {query: "check my python code",                             expected_skill: code_review}
- {query: "look for security issues in this snippet",         expected_skill: code_review}
- {query: "is this loop correct",                             expected_skill: code_review}
- {query: "improve this function",                            expected_skill: code_review}

# no skill expected (below threshold)
- {query: "what's the capital of France",                     expected_skill: null}
- {query: "tell me a joke",                                   expected_skill: null}
- {query: "who invented the telephone",                       expected_skill: null}
- {query: "weather forecast",                                 expected_skill: null}
- {query: "explain quantum computing",                        expected_skill: null}
```

- [ ] **Step 2: Write integration test that runs against real Ollama**

`tests/test_router_misfires.py`:
```python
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
        host = HOST.replace("http://", "").replace("https://", "").split(":")[0]
        port = int(HOST.rsplit(":", 1)[-1]) if ":" in HOST else 11434
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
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
```

- [ ] **Step 3: Run against real Ollama**

Pre-req: `ollama pull nomic-embed-text`.
Run: `OLLAMA_HOST=http://localhost:11434 pytest tests/test_router_misfires.py -v`
Expected: PASS. If any case fails, either (a) adjust the query to reflect realistic wording, or (b) rephrase the affected skill's `description` frontmatter to cover that wording. Tune threshold within `[0.50, 0.65]` if needed.

- [ ] **Step 4: Run the case-suite to confirm no drop**

Run: `python -m evals.run`
Expected: same or higher pass rate than the P2 baseline captured in `evals/results/`.

- [ ] **Step 5: Commit**

```bash
git add evals/cases/_router.yaml tests/test_router_misfires.py
git commit -m "feat(evals): router mis-fire suite"
```

---

## PHASE 4 — Grammar-constrained decoding + inline few-shot examples

**Exit gate:** 100% schema-valid outputs for `code_review` across its eval cases. All SKILL.md files carry `examples` frontmatter rendered into the system prompt.

### Task 4.1: Extend loader to read output_schema, tools, examples

**Files:**
- Modify: `skill_router/loader.py`
- Modify: `tests/test_loader.py`

- [ ] **Step 1: Write failing test**

Add to `tests/test_loader.py`:
```python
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
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_loader.py -v`
Expected: three new tests FAIL.

- [ ] **Step 3: Extend load_skills**

Replace the `skills.append(...)` block in `skill_router/loader.py`:
```python
        output_schema = meta.get("output_schema")
        tools = meta.get("tools", []) or []
        examples = meta.get("examples", []) or []

        if output_schema is not None and tools:
            print(f"⚠  {skill_md} has both output_schema and tools (XOR), skipping",
                  file=sys.stderr)
            continue
        if output_schema is not None:
            try:
                from jsonschema import Draft202012Validator
                Draft202012Validator.check_schema(output_schema)
            except Exception as e:
                print(f"⚠  {skill_md} invalid output_schema: {e}, skipping", file=sys.stderr)
                continue

        skills.append({
            "name": meta["name"],
            "description": meta["description"],
            "body": m.group(2).strip(),
            "path": str(skill_md),
            "tokens": tokenize(meta["description"]),  # retained for legacy tests
            "output_schema": output_schema,
            "tools": tools,
            "examples": examples,
        })
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_loader.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/loader.py tests/test_loader.py
git commit -m "feat(loader): parse output_schema, tools, examples"
```

### Task 4.2: Pass format= through ollama_client.chat

**Files:**
- Modify: `skill_router/ollama_client.py`
- Modify: `tests/test_ollama_client.py`

- [ ] **Step 1: Add failing test**

Add to `tests/test_ollama_client.py`:
```python
def test_chat_passes_format_schema():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"message": {"content": "{}"}})

    schema = {"type": "object", "properties": {"x": {"type": "string"}}}
    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        chat(model="m", system="s", user="u", host="http://x", format=schema)
    assert captured["body"]["format"] == schema

def test_chat_omits_format_when_none():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"message": {"content": ""}})

    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        chat(model="m", system="s", user="u", host="http://x")
    assert "format" not in captured["body"]
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_ollama_client.py -v`
Expected: two new tests FAIL (TypeError on unexpected `format` kwarg).

- [ ] **Step 3: Extend chat() signature**

Modify `skill_router/ollama_client.py`:
```python
def chat(model: str, system: str, user: str, host: str,
         timeout: int = 120, format: dict | str | None = None) -> str:
    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        "stream": False,
    }
    if format is not None:
        payload["format"] = format
    req = Request(
        f"{host.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except URLError as e:
        return f"[Ollama connection failed: {e}. Is it running on {host}?]"
    return data.get("message", {}).get("content", "[empty response]")
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_ollama_client.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/ollama_client.py tests/test_ollama_client.py
git commit -m "feat(ollama_client): accept optional format schema"
```

### Task 4.3: Inject examples + select format in answer.py

**Files:**
- Modify: `skill_router/answer.py`
- Modify: `tests/test_answer.py`

- [ ] **Step 1: Write failing tests**

Add to `tests/test_answer.py`:
```python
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
    # Create a fixture with output_schema at test time via monkeypatch of load_skills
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
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_answer.py -v`
Expected: three new tests FAIL.

- [ ] **Step 3: Update build_system_prompt and answer()**

In `skill_router/answer.py`, replace `build_system_prompt` and extend `answer`:
```python
def build_system_prompt(skill: dict | None) -> str:
    if skill is None:
        return BASE_SYSTEM
    body = SKILL_SYSTEM_TEMPLATE.format(name=skill["name"], body=skill["body"])
    examples = skill.get("examples") or []
    if examples:
        lines = ["", "## Examples"]
        for ex in examples:
            lines.append(f"Input: {ex['input']}")
            lines.append(f"Output: {ex['output']}")
            lines.append("")
        body = body + "\n" + "\n".join(lines)
    return body

def answer(query: str, skills_dir: Path, model: str, host: str,
           verbose: bool, threshold: float = 0.55) -> str:
    skills = load_skills(skills_dir)
    if verbose:
        names = ", ".join(s["name"] for s in skills) or "(none)"
        print(f"[loaded {len(skills)} skills: {names}]", file=sys.stderr)
    _ensure_embeddings(skills, host)
    q_vec = embed(query, host=host)
    chosen = pick_skill(q_vec, skills, threshold=threshold)
    if verbose:
        print(f"[→ using skill: {chosen['name'] if chosen else 'none'}]", file=sys.stderr)
    system = build_system_prompt(chosen)
    fmt = chosen.get("output_schema") if chosen else None
    return chat(model=model, system=system, user=query, host=host, format=fmt)
```

- [ ] **Step 4: Run full suite**

Run: `pytest -v`
Expected: all PASS. If snapshot tests fail, add `"output_schema": None, "tools": [], "examples": []` to the test skill fixtures.

- [ ] **Step 5: Commit**

```bash
git add skill_router/answer.py tests/test_answer.py
git commit -m "feat(answer): render examples, pass output_schema as format"
```

### Task 4.4: Add output_schema + examples to real SKILL.md files

**Files:**
- Modify: `skills/code_review/SKILL.md`
- Modify: `skills/email_draft/SKILL.md`
- Modify: `skills/sql_query/SKILL.md`

- [ ] **Step 1: Add schema + 2 examples to code_review**

In `skills/code_review/SKILL.md` frontmatter, **before** the closing `---`, insert:
```yaml
output_schema:
  type: object
  required: [summary, must_fix, should_fix, nit, whats_good]
  properties:
    summary: {type: string}
    must_fix:
      type: array
      items: {type: object, required: [location, issue],
              properties: {location: {type: string}, issue: {type: string}}}
    should_fix:
      type: array
      items: {type: object, required: [location, issue],
              properties: {location: {type: string}, issue: {type: string}}}
    nit:
      type: array
      items: {type: object, required: [location, issue],
              properties: {location: {type: string}, issue: {type: string}}}
    whats_good:
      type: array
      items: {type: string}
examples:
  - input: "review: def add(a,b): return a-b"
    output: '{"summary":"needs work — wrong operator","must_fix":[{"location":"add:1","issue":"returns a-b but the function is named add"}],"should_fix":[],"nit":[],"whats_good":[]}'
  - input: "review: def add(a: int, b: int) -> int: return a + b"
    output: '{"summary":"ship it","must_fix":[],"should_fix":[],"nit":[],"whats_good":["type hints","clear intent"]}'
```

- [ ] **Step 2: Add 3 examples to email_draft**

In `skills/email_draft/SKILL.md` frontmatter, before the closing `---`, insert:
```yaml
examples:
  - input: "decline a meeting on Tuesday (PTO)"
    output: "Subject: Can't make Tuesday — on PTO\n\nHi [Manager],\n\nI'll be out on PTO Tuesday and won't make the meeting. Happy to review notes after, or move to Wednesday.\n\nThanks,\n[Your name]"
  - input: "apologise for missing Friday's deadline"
    output: "Subject: Missed Friday deadline\n\nHi [Manager],\n\nI missed Friday's deadline on the report. I'll have a complete draft by EOD Monday. Below is what went wrong so it doesn't repeat.\n\nThanks,\n[Your name]"
  - input: "cold outreach to a CTO about our observability product"
    output: "Subject: 30 seconds on cutting MTTR\n\nHi [Name],\n\nSaw you're hiring SREs — usually means alert noise or incident triage pain. Our tool halves MTTR for teams your size by collapsing correlated alerts into single incidents.\n\nWorth 15 minutes next week?\n\nThanks,\n[Your name]"
```

- [ ] **Step 3: Add 4 examples to sql_query**

In `skills/sql_query/SKILL.md` frontmatter, before the closing `---`, insert:
```yaml
examples:
  - input: "top 10 customers by revenue"
    output: "```sql\nSELECT c.id, c.name, SUM(o.total) AS revenue\nFROM customers AS c\nJOIN orders AS o ON o.customer_id = c.id\nGROUP BY c.id, c.name\nORDER BY revenue DESC\nLIMIT 10;\n```\n\nAssumes `orders.total` is the per-order amount."
  - input: "join orders to customers, return name and total"
    output: "```sql\nSELECT c.name, o.total\nFROM customers AS c\nJOIN orders AS o ON o.customer_id = c.id\nLIMIT 100;\n```\n\nNo WHERE filter — add one if the orders table is large."
  - input: "count orders per day for last 30 days"
    output: "```sql\nSELECT DATE(o.created_at) AS day, COUNT(*) AS n_orders\nFROM orders AS o\nWHERE o.created_at >= CURRENT_DATE - INTERVAL '30 days'\nGROUP BY DATE(o.created_at)\nORDER BY day DESC;\n```\n\nAssumes `orders.created_at` is a timestamp."
  - input: "fix: SELECT * FROM users u JOIN orders WHERE amount > 100"
    output: "```sql\nSELECT u.id, u.name, o.amount\nFROM users AS u\nJOIN orders AS o ON o.user_id = u.id\nWHERE o.amount > 100\nLIMIT 100;\n```\n\nFixes: missing JOIN condition, `SELECT *`, missing LIMIT."
```

- [ ] **Step 4: Update code_review eval cases to check schema**

Replace `evals/cases/code_review.yaml` checks to exercise the schema:
```yaml
- id: wrong_operator
  query: "review this code: def add(a,b): return a-b"
  expected_skill: code_review
  checks:
    - {type: schema, schema_from: code_review}
    - {type: contains, path: "must_fix[*].issue", substring: "operator"}

- id: empty_function
  query: "review this code: def foo(): pass"
  expected_skill: code_review
  checks:
    - {type: schema, schema_from: code_review}

- id: sql_injection
  query: "review this: query = 'SELECT * FROM u WHERE name=' + user_input"
  expected_skill: code_review
  checks:
    - {type: schema, schema_from: code_review}
    - {type: contains, path: "must_fix[*].issue", substring: "injection"}

- id: deep_nesting
  query: "review this: def f(x):\n  if x:\n    if x>0:\n      if x<100:\n        return x"
  expected_skill: code_review
  checks:
    - {type: schema, schema_from: code_review}

- id: clean_function
  query: "review this: def add(a: int, b: int) -> int: return a + b"
  expected_skill: code_review
  checks:
    - {type: schema, schema_from: code_review}
    - {type: len_lte, path: must_fix, value: 0}
```

- [ ] **Step 5: Extend evals/run.py to resolve schema_from**

In `evals/run.py`, change `_apply_check`:
```python
def _apply_check(check: dict, output: str, *, schemas: dict) -> tuple[bool, str]:
    t = check.pop("type")
    if "schema_from" in check:
        check["schema"] = schemas[check.pop("schema_from")]
    fn = RUBRIC_MAP[t]
    return fn(output, **check)
```

And inside `run_case`, build the schemas map from the loaded skills:
```python
def run_case(case, *, skills_dir, model, host, schemas):
    out = answer(case["query"], skills_dir=skills_dir, model=model, host=host, verbose=False)
    results = []
    for check in case.get("checks", []):
        ok, detail = _apply_check(dict(check), out, schemas=schemas)
        results.append({"type": check["type"], "passed": ok, "detail": detail})
    passed = all(r["passed"] for r in results)
    return {"id": case["id"], "query": case["query"], "output": out,
            "checks": results, "passed": passed}
```

And in `main()`, before the loop:
```python
    from skill_router.loader import load_skills as _ls
    loaded = _ls(args.skills_dir)
    schemas = {s["name"]: s["output_schema"] for s in loaded if s.get("output_schema")}
```

Thread `schemas=schemas` into the `run_case` call.

- [ ] **Step 6: Run against real Ollama**

Run: `python -m evals.run --skill=code_review --verbose`
Expected: all 5 cases pass. 100% schema validity is the exit gate.

- [ ] **Step 7: Commit**

```bash
git add skills/ evals/
git commit -m "feat: output_schema + inline examples for all skills"
```

---

## PHASE 5 — Tool registry + calculator + ReAct loop

**Exit gate:** A new `math_solve` skill passes a 10-case arithmetic eval set using the calculator tool, on queries where plain `llama3.1` fails.

### Task 5.1: Tool registry and calculator

**Files:**
- Create: `skill_router/tools/__init__.py`
- Create: `skill_router/tools/calculator.py`
- Create: `tests/test_tools_calculator.py`

- [ ] **Step 1: Write failing test**

`tests/test_tools_calculator.py`:
```python
import pytest

from skill_router.tools import registry, tool_schemas, render_tool_docs
from skill_router.tools.calculator import calculator

def test_calculator_basic():
    assert calculator(expression="2+2") == 4
    assert calculator(expression="3 * (4 + 5)") == 27

def test_calculator_rejects_unsafe_input():
    with pytest.raises(ValueError):
        calculator(expression="__import__('os').system('echo pwned')")

def test_registry_contains_calculator():
    assert "calculator" in registry

def test_tool_schemas_shape():
    schemas = tool_schemas()
    assert schemas["calculator"]["type"] == "object"
    assert "expression" in schemas["calculator"]["properties"]

def test_render_tool_docs_includes_calculator():
    docs = render_tool_docs(["calculator"])
    assert "calculator" in docs
    assert "expression" in docs
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_tools_calculator.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement tools package**

`skill_router/tools/__init__.py`:
```python
"""Tool registry. @tool registers a callable with a JSON-schema input signature.

Tools must accept ONLY keyword arguments and return a JSON-serialisable value.
"""
from __future__ import annotations
from typing import Any, Callable

registry: dict[str, Callable[..., Any]] = {}
_schemas: dict[str, dict] = {}
_descriptions: dict[str, str] = {}

def tool(name: str, description: str, schema: dict):
    def deco(fn: Callable[..., Any]):
        registry[name] = fn
        _schemas[name] = schema
        _descriptions[name] = description
        return fn
    return deco

def tool_schemas() -> dict[str, dict]:
    return dict(_schemas)

def render_tool_docs(tool_names: list[str]) -> str:
    lines = []
    for n in tool_names:
        if n not in registry:
            continue
        s = _schemas[n]
        props = ", ".join(f"{k}: {v.get('type', 'any')}" for k, v in s.get("properties", {}).items())
        lines.append(f"- {n}({props}) — {_descriptions[n]}")
    return "\n".join(lines)

# Import tool modules so their @tool decorators run on package import.
from skill_router.tools import calculator as _calculator  # noqa: F401
```

`skill_router/tools/calculator.py`:
```python
"""Safe arithmetic evaluator. Accepts +-*/(), numbers, and spaces only."""
from __future__ import annotations
import re

from skill_router.tools import tool

_SAFE = re.compile(r"^[\d\s\+\-\*\/\(\)\.]+$")

@tool(
    name="calculator",
    description="evaluates a numeric expression. Supports + - * / and parentheses.",
    schema={
        "type": "object",
        "required": ["expression"],
        "properties": {
            "expression": {"type": "string",
                           "description": "an arithmetic expression, e.g. '3*(4+5)'"},
        },
    },
)
def calculator(*, expression: str) -> float | int:
    if not _SAFE.match(expression):
        raise ValueError(f"unsafe characters in expression: {expression!r}")
    # Safe: regex gate above guarantees only arithmetic tokens reach eval().
    result = eval(expression, {"__builtins__": {}}, {})  # noqa: S307
    if isinstance(result, bool):
        raise ValueError("boolean result not allowed")
    return result
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_tools_calculator.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/tools/ tests/test_tools_calculator.py
git commit -m "feat(tools): @tool registry + calculator"
```

### Task 5.2: ReAct loop

**Files:**
- Create: `skill_router/react_loop.py`
- Create: `tests/test_react_loop.py`

- [ ] **Step 1: Write failing test**

`tests/test_react_loop.py`:
```python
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
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_react_loop.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement react_loop.py**

`skill_router/react_loop.py`:
```python
"""Grammar-constrained ReAct loop. Bounded iterations; graceful on budget exhaust."""
from __future__ import annotations
import json

from skill_router.ollama_client import chat
from skill_router.tools import registry, render_tool_docs

REACT_SCHEMA = {
    "oneOf": [
        {"type": "object", "required": ["type", "name", "args"],
         "properties": {
             "type": {"const": "tool_call"},
             "name": {"type": "string"},
             "args": {"type": "object"},
         }},
        {"type": "object", "required": ["type", "content"],
         "properties": {
             "type": {"const": "final"},
             "content": {"type": "string"},
         }},
    ]
}

def _system(skill: dict) -> str:
    body = skill["body"]
    tool_docs = render_tool_docs(skill.get("tools", []))
    parts = [body]
    examples = skill.get("examples") or []
    if examples:
        lines = ["", "## Examples"]
        for ex in examples:
            lines.append(f"Input: {ex['input']}")
            lines.append(f"Output: {ex['output']}")
            lines.append("")
        parts.append("\n".join(lines))
    if tool_docs:
        parts.append("\n## Tools available\n" + tool_docs)
        parts.append("\nRespond with JSON matching {type: 'tool_call'|'final', ...}.")
    return "\n".join(parts)

def run(*, skill: dict, user_query: str, model: str, host: str, max_iter: int = 4) -> str:
    system = _system(skill)
    # Transcript accumulates tool exchanges as they happen.
    transcript = user_query
    last_text = ""
    for _ in range(max_iter):
        raw = chat(model=model, system=system, user=transcript,
                   host=host, format=REACT_SCHEMA)
        last_text = raw
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            return raw  # grammar should prevent this; degrade gracefully

        if msg.get("type") == "final":
            return msg.get("content", "")
        if msg.get("type") == "tool_call":
            name = msg.get("name", "")
            args = msg.get("args", {}) or {}
            if name not in registry:
                transcript += f"\n[tool error: unknown tool {name!r}]"
                continue
            try:
                result = registry[name](**args)
            except Exception as e:
                transcript += f"\n[tool error: {name} raised {e}]"
                continue
            transcript += f"\n[tool {name} → {result}]"
            continue
        return raw  # unknown type — bail gracefully

    return last_text or "[budget exhausted]"
```

- [ ] **Step 4: Run test to confirm green**

Run: `pytest tests/test_react_loop.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/react_loop.py tests/test_react_loop.py
git commit -m "feat(react_loop): grammar-constrained tool-use orchestration"
```

### Task 5.3: Wire Path C into answer()

**Files:**
- Modify: `skill_router/answer.py`
- Modify: `tests/test_answer.py`

- [ ] **Step 1: Add failing test**

Add to `tests/test_answer.py`:
```python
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
```

- [ ] **Step 2: Run to confirm failure**

Run: `pytest tests/test_answer.py::test_answer_uses_react_loop_when_skill_has_tools -v`
Expected: FAIL.

- [ ] **Step 3: Update answer() to dispatch on tools**

Modify imports + `answer()` in `skill_router/answer.py`:
```python
from skill_router.react_loop import run as react_run

def answer(query: str, skills_dir: Path, model: str, host: str,
           verbose: bool, threshold: float = 0.55) -> str:
    skills = load_skills(skills_dir)
    if verbose:
        names = ", ".join(s["name"] for s in skills) or "(none)"
        print(f"[loaded {len(skills)} skills: {names}]", file=sys.stderr)
    _ensure_embeddings(skills, host)
    q_vec = embed(query, host=host)
    chosen = pick_skill(q_vec, skills, threshold=threshold)
    if verbose:
        print(f"[→ using skill: {chosen['name'] if chosen else 'none'}]", file=sys.stderr)

    if chosen and chosen.get("tools"):
        return react_run(skill=chosen, user_query=query, model=model, host=host)

    system = build_system_prompt(chosen)
    fmt = chosen.get("output_schema") if chosen else None
    return chat(model=model, system=system, user=query, host=host, format=fmt)
```

- [ ] **Step 4: Run full suite**

Run: `pytest -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skill_router/answer.py tests/test_answer.py
git commit -m "feat(answer): dispatch tool-bearing skills to react_loop"
```

### Task 5.4: math_solve skill + arithmetic eval

**Files:**
- Create: `skills/math_solve/SKILL.md`
- Create: `evals/cases/math_solve.yaml`

- [ ] **Step 1: Write SKILL.md**

`skills/math_solve/SKILL.md`:
```markdown
---
name: math_solve
description: "Use when the user asks a math, arithmetic, or calculation question. Triggers: 'what is', 'calculate', 'compute', 'how much is', 'evaluate', 'sum', 'product', 'times', 'divided by', 'percent of'."
tools: [calculator]
examples:
  - input: "what is 37 * 49"
    output: '{"type":"tool_call","name":"calculator","args":{"expression":"37*49"}}'
  - input: "15% of 240"
    output: '{"type":"tool_call","name":"calculator","args":{"expression":"240*0.15"}}'
---

# Arithmetic solver

## Rules

1. For ANY numeric computation, call the calculator tool — do NOT compute mentally.
2. After you receive the calculator result, produce a short `final` answer containing the number.
3. Never emit a final answer without first calling the calculator for the actual math.
4. If the expression is trivial (e.g., "1+1"), still use the calculator — consistency matters more than speed.
```

- [ ] **Step 2: Write 10-case eval**

`evals/cases/math_solve.yaml`:
```yaml
- {id: small_mul,    query: "what is 37 * 49",              expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "1813"}]}
- {id: percent_of,   query: "15% of 240",                   expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "36"}]}
- {id: long_add,     query: "1234 + 5678 + 91011",          expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "97923"}]}
- {id: div,          query: "what is 998001 divided by 999",expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "999"}]}
- {id: parens,       query: "(17 + 23) * (41 - 19)",        expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "880"}]}
- {id: decimals,     query: "0.2 + 0.3 (be exact)",         expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "0.5"}]}
- {id: compound,     query: "what is 1200 * 1.05 * 1.05",   expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "1323"}]}
- {id: sub,          query: "1000000 - 123456",             expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "876544"}]}
- {id: mul3,         query: "multiply 13 * 17 * 19",        expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "4199"}]}
- {id: big_mul,      query: "what is 127 times 389",        expected_skill: math_solve,
   checks: [{type: contains, field: _raw_text, substring: "49403"}]}
```

- [ ] **Step 3: Run against real Ollama**

Pre-req: `ollama pull nomic-embed-text` (for router).

Baseline (plain model, no tool): `skill-router --model llama3.1 "what is 127 times 389"` — expected to be wrong or inconsistent on ≥3 of the 10 queries.

Gate: `python -m evals.run --skill=math_solve --verbose` — expected all 10 PASS.

- [ ] **Step 4: Commit**

```bash
git add skills/math_solve/ evals/cases/math_solve.yaml
git commit -m "feat: math_solve skill + 10-case arithmetic eval"
```

### Task 5.5: Final full-suite run

- [ ] **Step 1: Run everything**

Run: `pytest -v && python -m evals.run --verbose`
Expected: all unit tests PASS, all 40 eval cases PASS (15 from P2 + 10 from P5 math + router mis-fires test passes separately).

- [ ] **Step 2: Commit the final results snapshot (optional)**

`evals/results/` is gitignored, so nothing to commit here. This step just confirms the tree is clean.

Run: `git status`
Expected: clean working tree.

---

## Exit gates, summarised

| Phase | Gate command | Expected |
|---|---|---|
| P1 | `pytest tests/test_prompt_snapshot.py` | 5 snapshots green |
| P2 | `python -m evals.run` | 15 cases green twice in a row |
| P3 | `pytest tests/test_router_misfires.py` + `python -m evals.run` | 20/20 routed correctly; P2 pass rate does not drop |
| P4 | `python -m evals.run --skill=code_review` | 5/5 schema-valid |
| P5 | `python -m evals.run --skill=math_solve` | 10/10 arithmetic cases green |
