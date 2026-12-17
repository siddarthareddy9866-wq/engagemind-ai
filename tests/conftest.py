import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import database as db  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Every test gets its own empty database."""
    monkeypatch.setenv("ENGAGEMIND_DB", str(tmp_path / "test.db"))
    db.init_db()


@pytest.fixture
def business():
    bid = db.create_business({"name": "Test Co", "industry": "Technology", "platforms": ["Instagram"]})
    return db.get_business(bid)


def make_post(**changes):
    post = {"posted_date": "2026-10-01", "platform": "Instagram", "content_format": "Carousel",
            "topic": "Educational", "caption": "hello", "likes": 80, "comments": 10, "shares": 10,
            "reach": 1000, "impressions": 1400}
    post.update(changes)
    return post
