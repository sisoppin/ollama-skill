from skill_router.router import pick_skill, cosine

def _skill(name, desc, vec):
    return {"name": name, "description": desc, "body": "b",
            "path": "p", "embedding": vec}

def test_cosine_basic():
    assert cosine([1, 0, 0], [1, 0, 0]) == 1.0
    assert cosine([1, 0, 0], [0, 1, 0]) == 0.0

def test_picks_highest_cosine_above_threshold():
    skills = [
        _skill("email", "d", [1.0, 0.0, 0.0]),
        _skill("sql",   "d", [0.0, 1.0, 0.0]),
    ]
    chosen = pick_skill([0.9, 0.1, 0.0], skills, threshold=0.55)
    assert chosen["name"] == "email"

def test_below_threshold_returns_none():
    skills = [_skill("email", "d", [1.0, 0.0, 0.0])]
    assert pick_skill([0.0, 0.0, 1.0], skills, threshold=0.55) is None

def test_empty_skills_returns_none():
    assert pick_skill([1.0, 0.0, 0.0], [], threshold=0.55) is None
