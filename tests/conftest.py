from pathlib import Path
import pytest

@pytest.fixture
def fixtures_skills_dir() -> Path:
    return Path(__file__).parent / "fixtures" / "skills"
