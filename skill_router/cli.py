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
