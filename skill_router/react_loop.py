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
