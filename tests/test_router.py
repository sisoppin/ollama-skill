from skill_router.loader import tokenize
from skill_router.router import pick_skill

def _skill(name, desc):
    return {"name": name, "description": desc, "body": "b",
            "path": "p", "tokens": tokenize(desc)}

SKILLS = [
    _skill("email", "draft email reply message"),
    _skill("sql",   "write SQL query select join"),
]

def test_picks_highest_scoring_skill():
    chosen = pick_skill("write an email reply to my manager", SKILLS)
    assert chosen is not None
    assert chosen["name"] == "email"

def test_below_threshold_returns_none():
    assert pick_skill("hello world", SKILLS) is None

def test_empty_skill_list_returns_none():
    assert pick_skill("anything", []) is None
