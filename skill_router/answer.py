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
