from evals.rubrics import (
    check_contains, check_not_contains, check_banned,
    check_len_lte, check_schema, Rubric,
)

SCHEMA = {
    "type": "object",
    "required": ["summary", "must_fix"],
    "properties": {
        "summary": {"type": "string"},
        "must_fix": {"type": "array"},
    },
}

def test_check_contains_field():
    ok, _ = check_contains({"summary": "looks good, ship it"}, field="summary", substring="ship")
    assert ok

def test_check_contains_jsonpath():
    ok, _ = check_contains({"must_fix": [{"issue": "operator wrong"}]},
                           path="must_fix[*].issue", substring="operator")
    assert ok

def test_check_not_contains_field():
    ok, _ = check_not_contains({"summary": "perfect"}, field="summary", substring="ship it")
    assert ok

def test_check_banned_hits():
    ok, detail = check_banned("I hope this email finds you well",
                              phrases=["I hope this email finds you well"])
    assert not ok
    assert "I hope" in detail

def test_check_len_lte():
    ok, _ = check_len_lte({"must_fix": []}, path="must_fix", value=0)
    assert ok
    ok, _ = check_len_lte({"must_fix": [1, 2]}, path="must_fix", value=1)
    assert not ok

def test_check_schema_pass():
    ok, _ = check_schema({"summary": "x", "must_fix": []}, schema=SCHEMA)
    assert ok

def test_check_schema_fail():
    ok, detail = check_schema({"summary": 5, "must_fix": []}, schema=SCHEMA)
    assert not ok
    assert "summary" in detail
