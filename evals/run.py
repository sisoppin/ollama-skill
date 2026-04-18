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

def _apply_check(check: dict, output: str, *, schemas: dict) -> tuple[bool, str]:
    t = check.pop("type")
    if "schema_from" in check:
        check["schema"] = schemas[check.pop("schema_from")]
    fn = RUBRIC_MAP[t]
    return fn(output, **check)

def run_case(case: dict, *, skills_dir: Path, model: str, host: str, schemas: dict) -> dict:
    out = answer(case["query"], skills_dir=skills_dir, model=model, host=host, verbose=False)
    results = []
    for check in case.get("checks", []):
        ok, detail = _apply_check(dict(check), out, schemas=schemas)
        results.append({"type": check["type"], "passed": ok, "detail": detail})
    passed = all(r["passed"] for r in results)
    return {"id": case["id"], "query": case["query"], "output": out,
            "checks": results, "passed": passed}

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--skill", help="Run only one skill's cases")
    p.add_argument("--model", default="llama3.1")
    p.add_argument("--host", default="http://localhost:11434")
    p.add_argument("--skills-dir", default="./skills", type=Path)
    p.add_argument("--cases-dir", default="./evals/cases", type=Path)
    p.add_argument("--results-dir", default="./evals/results", type=Path)
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--diff", choices=["last"], default=None)
    args = p.parse_args()

    from skill_router.loader import load_skills as _ls
    loaded = _ls(args.skills_dir)
    schemas = {s["name"]: s["output_schema"] for s in loaded if s.get("output_schema")}

    args.results_dir.mkdir(parents=True, exist_ok=True)
    case_files = sorted(args.cases_dir.glob("*.yaml"))
    if args.skill:
        case_files = [f for f in case_files if f.stem == args.skill]

    summary = []
    for cf in case_files:
        skill_name = cf.stem
        cases = yaml.safe_load(cf.read_text()) or []
        for case in cases:
            result = run_case(case, skills_dir=args.skills_dir, model=args.model, host=args.host, schemas=schemas)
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

    if args.diff == "last":
        previous = sorted(args.results_dir.glob("*.json"))[:-1]  # exclude the one we just wrote
        if previous:
            old = json.loads(previous[-1].read_text())
            old_map = {(s["skill"], s["id"]): s["passed"] for s in old}
            for s in summary:
                key = (s["skill"], s["id"])
                if key in old_map and old_map[key] and not s["passed"]:
                    print(f"REGRESSION: {key[0]}/{key[1]} was green, now red")

    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
