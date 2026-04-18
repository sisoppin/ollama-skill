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
            "tokens": tokenize(meta["description"]),
            "output_schema": output_schema,
            "tools": tools,
            "examples": examples,
        })
    return skills
