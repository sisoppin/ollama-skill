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
