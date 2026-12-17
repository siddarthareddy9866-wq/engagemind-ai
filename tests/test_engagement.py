from backend import database as db
from backend.engagement import (data_context, engagement_rate, group_performance, patterns,
                                period_comparison, summary, to_frame)
from conftest import make_post


def test_formula():
    assert engagement_rate(80, 10, 10, 1000) == 10.0
    assert engagement_rate(1, 1, 1, 0) is None
    assert engagement_rate(None, 1, 1, 100) is None


def test_missing_values_are_not_zero(business):
    db.add_post(business["id"], make_post())
    db.add_post(business["id"], make_post(reach=None, caption="b"))
    s = summary(to_frame(db.get_posts(business["id"])))
    assert (s["posts"], s["rated_posts"], s["avg_rate"]) == (2, 1, 10.0)
    assert s["reach"] == 1000 and s["engagements"] == 200


def test_groups_and_patterns(business):
    for n in range(2):
        db.add_post(business["id"], make_post(caption=f"c{n}"))
        db.add_post(business["id"], make_post(content_format="Image", topic="Promo", likes=10, comments=0,
                                              shares=0, caption=f"i{n}"))
    df = to_frame(db.get_posts(business["id"]))
    table = group_performance(df, "content_format").set_index("content_format")
    assert table.loc["Carousel", "avg_rate"] == 10 and table.loc["Image", "avg_rate"] == 1
    assert any(p["value"] == "Carousel" for p in patterns(df)["strong"])
    assert any(p["value"] == "Promo" for p in patterns(df)["weak"])


def test_empty_workspace():
    df = to_frame([])
    assert summary(df)["avg_rate"] is None
    assert period_comparison(df) is None
    assert "No posts" in data_context(df)


def test_period_comparison(business):
    db.add_post(business["id"], make_post(posted_date="2026-09-01", likes=30))
    db.add_post(business["id"], make_post(posted_date="2026-10-05"))
    c = period_comparison(to_frame(db.get_posts(business["id"])))
    assert c["recent"]["avg_rate"] == 10.0 and c["previous"]["avg_rate"] == 5.0
