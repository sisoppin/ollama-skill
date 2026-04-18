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
