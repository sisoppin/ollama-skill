#!/usr/bin/env python3
"""
Skill router for Ollama.

What it does:
  1. Scans ./skills/ for SKILL.md files.
  2. Reads their YAML frontmatter (name + description).
  3. For each user query, picks the most relevant skill via keyword overlap.
  4. Injects that skill's body into the system prompt.
  5. Calls Ollama's /api/chat endpoint.

The point: your small/local model doesn't need to be smart about WHICH
instructions to follow. The router hands it the right instructions every time.

Usage:
    python skill_router.py "write me a SQL query to find top customers"
    python skill_router.py --interactive --verbose
    python skill_router.py --model qwen2.5:7b --skills-dir ./skills "review this code: ..."
"""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

try:
    import yaml
except ImportError:
    print("Install PyYAML first:  pip install pyyaml", file=sys.stderr)
    sys.exit(1)


# Generic English stopwords — we strip these before keyword matching
# so "write me an email" doesn't match every skill that mentions "an".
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
    """Lowercase, strip punctuation, drop stopwords and 1-2 char noise."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if t not in STOPWORDS and len(t) > 2}


def load_skills(skills_dir: Path) -> list[dict]:
    """Find every SKILL.md under skills_dir and parse it."""
    skills = []
    if not skills_dir.exists():
        print(f"Skills directory not found: {skills_dir}", file=sys.stderr)
        return skills

    for skill_md in skills_dir.rglob("SKILL.md"):
        raw = skill_md.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
        if not m:
            print(f"⚠  {skill_md} missing YAML frontmatter, skipping", file=sys.stderr)
            continue

        meta = yaml.safe_load(m.group(1)) or {}
        body = m.group(2).strip()

        if "name" not in meta or "description" not in meta:
            print(f"⚠  {skill_md} missing name/description, skipping", file=sys.stderr)
            continue

        skills.append({
            "name": meta["name"],
            "description": meta["description"],
            "body": body,
            "path": str(skill_md),
            # Pre-tokenize the description once, so matching is cheap per query
            "tokens": tokenize(meta["description"]),
        })
    return skills


def pick_skill(query: str, skills: list[dict], threshold: int = 2) -> dict | None:
    """
    Score each skill by how many distinct keywords overlap between the query
    and the skill's description. Return the top one if it clears the threshold.

    This is deliberately dumb. Upgrade path: use embeddings (see README).
    """
    q_tokens = tokenize(query)
    scored = [(len(q_tokens & s["tokens"]), s) for s in skills]
    scored.sort(key=lambda x: x[0], reverse=True)

    if not scored:
        return None
    best_score, best = scored[0]
    return best if best_score >= threshold else None


def call_ollama(model: str, system: str, user: str, host: str) -> str:
    """Call Ollama's native chat API. No extra dependencies needed."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
    }
    req = Request(
        f"{host.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except URLError as e:
        return f"[Ollama connection failed: {e}. Is it running on {host}?]"
    return data.get("message", {}).get("content", "[empty response]")


BASE_SYSTEM = "You are a helpful assistant. Answer the user's question directly and clearly."

SKILL_SYSTEM_TEMPLATE = """You are a helpful assistant. Answer the user's question directly.

A relevant skill has been loaded for this task. Follow its instructions carefully:

--- SKILL: {name} ---
{body}
--- END SKILL ---

Follow the skill's rules and output format strictly."""


def answer(query: str, skills_dir: Path, model: str, host: str, verbose: bool) -> str:
    skills = load_skills(skills_dir)
    if verbose:
        names = ", ".join(s["name"] for s in skills) or "(none)"
        print(f"[loaded {len(skills)} skills: {names}]", file=sys.stderr)

    chosen = pick_skill(query, skills)
    if chosen:
        if verbose:
            print(f"[→ using skill: {chosen['name']}]", file=sys.stderr)
        system = SKILL_SYSTEM_TEMPLATE.format(name=chosen["name"], body=chosen["body"])
    else:
        if verbose:
            print("[→ no skill matched, using base prompt]", file=sys.stderr)
        system = BASE_SYSTEM

    return call_ollama(model, system, query, host)


def main():
    p = argparse.ArgumentParser(description="Route queries through SKILL.md files to Ollama.")
    p.add_argument("query", nargs="?", help="User query (omit with --interactive)")
    p.add_argument("--model", default="llama3.1", help="Ollama model tag (default: llama3.1)")
    p.add_argument("--skills-dir", default="./skills", type=Path)
    p.add_argument("--host", default="http://localhost:11434")
    p.add_argument("--interactive", action="store_true", help="REPL mode")
    p.add_argument("--verbose", action="store_true", help="Show which skill fired")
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
