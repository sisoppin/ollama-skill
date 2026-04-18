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
