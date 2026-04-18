"""Top-level orchestration. Loads skills, picks one, builds prompt, calls client."""
from __future__ import annotations
import sys
from pathlib import Path

from skill_router.loader import load_skills
from skill_router.router import pick_skill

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

from skill_router.ollama_client import chat, embed
from skill_router.react_loop import run as react_run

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
        print(f"[→ using skill: {chosen['name'] if chosen else 'none'}]", file=sys.stderr)

    if chosen and chosen.get("tools"):
        return react_run(skill=chosen, user_query=query, model=model, host=host)

    system = build_system_prompt(chosen)
    fmt = chosen.get("output_schema") if chosen else None
    return chat(model=model, system=system, user=query, host=host, format=fmt)
