import pytest

from skill_router.tools import registry, tool_schemas, render_tool_docs
from skill_router.tools.calculator import calculator

def test_calculator_basic():
    assert calculator(expression="2+2") == 4
    assert calculator(expression="3 * (4 + 5)") == 27

def test_calculator_rejects_unsafe_input():
    with pytest.raises(ValueError):
        calculator(expression="__import__('os').system('echo pwned')")

def test_registry_contains_calculator():
    assert "calculator" in registry

def test_tool_schemas_shape():
    schemas = tool_schemas()
    assert schemas["calculator"]["type"] == "object"
    assert "expression" in schemas["calculator"]["properties"]

def test_render_tool_docs_includes_calculator():
    docs = render_tool_docs(["calculator"])
    assert "calculator" in docs
    assert "expression" in docs
