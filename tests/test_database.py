import sqlite3

import pytest

from backend import database as db
from backend.sample_data import load_demo_data
from conftest import make_post


def test_tables_created():
    with db.connect() as conn:
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"businesses", "posts", "engagement_metrics", "recommendations", "campaigns", "feedback",
            "memory_log", "demo_records"} <= names


def test_businesses_are_separate(business):
    other = db.create_business({"name": "Other", "industry": "Pet grooming", "platforms": ["LinkedIn"]})
    post_id = db.add_post(business["id"], make_post())
    assert db.get_posts(other) == []
    with pytest.raises(ValueError):
        db.update_post(other, post_id, make_post(topic="stolen"))
    db.delete_post(other, post_id)
    assert len(db.get_posts(business["id"])) == 1
    assert db.get_business(other)["bank_key"] != business["bank_key"]


def test_delete_business_cascades(business):
    db.add_post(business["id"], make_post())
    db.delete_business(business["id"])
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM engagement_metrics").fetchone()[0] == 0


def test_validation(business):
    with pytest.raises(ValueError):
        db.create_business({"name": "", "industry": "x", "platforms": ["Instagram"]})
    for bad in [{"platform": "Orkut"}, {"likes": -1}, {"topic": " "}, {"posted_date": "yesterday"}]:
        with pytest.raises(ValueError):
            db.add_post(business["id"], make_post(**bad))
    with pytest.raises(sqlite3.IntegrityError):
        db.add_post(999, make_post())


def test_injection_is_stored_as_text(business):
    db.add_post(business["id"], make_post(caption="'); DROP TABLE posts;--"))
    assert db.get_posts(business["id"])[0]["caption"].startswith("');")


def test_demo_data_loads_once():
    assert load_demo_data() == 4
    assert load_demo_data() == 0
    assert all(len(db.get_posts(b["id"])) >= 16 for b in db.list_businesses())
