"""Deterministic engagement maths. No AI is used anywhere in this file.

Engagement rate (per post) = (likes + comments + shares) / reach * 100
If any of those four values is missing, or reach is 0, the rate is "not
available" and the post is left out of rate averages (never treated as 0).
"""
import pandas as pd

from .models import METRICS

FORMULA = "Engagement rate = (likes + comments + shares) ÷ reach × 100"
MIN_GROUP = 2  # a pattern needs at least this many posts


def engagement_rate(likes, comments, shares, reach) -> float | None:
    values = (likes, comments, shares, reach)
    if any(v is None or pd.isna(v) for v in values) or reach <= 0:
        return None
    return round((likes + comments + shares) / reach * 100, 2)


def to_frame(posts: list[dict]) -> pd.DataFrame:
    columns = ["id", "business_id", "posted_date", "platform", "content_format", "topic", "caption", *METRICS]
    df = pd.DataFrame(posts) if posts else pd.DataFrame(columns=columns)
    for m in METRICS:
        df[m] = pd.to_numeric(df[m], errors="coerce")
    df["posted_date"] = pd.to_datetime(df["posted_date"], errors="coerce")
    df["engagements"] = df[["likes", "comments", "shares"]].sum(axis=1, min_count=3)
    df["rate"] = pd.to_numeric(pd.Series(
        [engagement_rate(r.likes, r.comments, r.shares, r.reach) for r in df.itertuples()],
        index=df.index, dtype="float64"))
    return df


def summary(df: pd.DataFrame) -> dict:
    rated = df.dropna(subset=["rate"])
    out = {"posts": len(df), "rated_posts": len(rated),
           "engagements": int(df[["likes", "comments", "shares"]].sum().sum()),
           "avg_rate": round(float(rated["rate"].mean()), 2) if len(rated) else None,
           "weighted_rate": round(float(rated["engagements"].sum() / rated["reach"].sum() * 100), 2) if len(rated) else None,
           "best": None, "worst": None}
    for m in METRICS:
        out[m] = int(df[m].sum())
    if len(rated):
        out["best"] = rated.loc[rated["rate"].idxmax()].to_dict()
        out["worst"] = rated.loc[rated["rate"].idxmin()].to_dict()
    return out


def group_performance(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Average rate per format/topic/platform and its lift over the overall average."""
    rated = df.dropna(subset=["rate"])
    if rated.empty:
        return pd.DataFrame(columns=[column, "posts", "avg_rate", "avg_reach", "lift_pct"])
    overall = rated["rate"].mean()
    out = rated.groupby(column).agg(posts=("rate", "size"), avg_rate=("rate", "mean"),
                                    avg_reach=("reach", "mean")).reset_index()
    out["lift_pct"] = ((out["avg_rate"] / overall - 1) * 100) if overall else 0
    return out.round({"avg_rate": 2, "avg_reach": 0, "lift_pct": 1}).sort_values("avg_rate", ascending=False)


def patterns(df: pd.DataFrame, threshold: float = 10.0) -> dict:
    """Strong and weak content groups (measured correlations, not causes)."""
    strong, weak = [], []
    for column, label in [("content_format", "format"), ("topic", "topic"), ("platform", "platform")]:
        for row in group_performance(df, column).to_dict("records"):
            if row["posts"] < MIN_GROUP or abs(row["lift_pct"]) < threshold:
                continue
            item = {"dimension": label, "value": row[column], "posts": int(row["posts"]),
                    "avg_rate": row["avg_rate"], "lift_pct": row["lift_pct"]}
            (strong if row["lift_pct"] > 0 else weak).append(item)
    strong.sort(key=lambda x: -x["lift_pct"])
    weak.sort(key=lambda x: x["lift_pct"])
    return {"strong": strong, "weak": weak}


def period_comparison(df: pd.DataFrame, days: int = 30) -> dict | None:
    """Last `days` days (ending at the newest post) vs the `days` before that."""
    if df.empty:
        return None
    end = df["posted_date"].max()
    cut, start = end - pd.Timedelta(days=days), end - pd.Timedelta(days=2 * days)
    recent = summary(df[df["posted_date"] > cut])
    previous = summary(df[(df["posted_date"] > start) & (df["posted_date"] <= cut)])
    return {"days": days, "end": end.date().isoformat(), "recent": recent, "previous": previous}


def describe_post(p: dict) -> str:
    day = pd.to_datetime(p["posted_date"]).date().isoformat()
    rate = "n/a" if pd.isna(p.get("rate")) else f"{p['rate']:.2f}%"
    caption = str(p.get("caption") or "")[:90]
    nums = ", ".join(f"{m} {'n/a' if pd.isna(p[m]) else int(p[m])}" for m in ["likes", "comments", "shares", "reach"])
    return (f"#{int(p['id'])} {day} {p['platform']} {p['content_format']} | topic: {p['topic']} | "
            f"rate {rate} ({nums}) | \"{caption}\"")


def data_context(df: pd.DataFrame) -> str:
    """Compact, factual text about one business's posts, given to the LLM."""
    if df.empty:
        return "No posts have been recorded yet."
    s = summary(df)
    lines = [FORMULA,
             f"Posts: {s['posts']} ({s['rated_posts']} with a rate). Mean engagement rate: {s['avg_rate']}%."]
    for column, title in [("content_format", "By format"), ("topic", "By topic"), ("platform", "By platform")]:
        rows = group_performance(df, column).to_dict("records")
        lines.append(f"{title}: " + "; ".join(
            f"{r[column]} {r['avg_rate']}% (n={int(r['posts'])}, {r['lift_pct']:+.0f}%)" for r in rows))
    rated = df.dropna(subset=["rate"]).sort_values("rate", ascending=False)
    lines.append("Top posts:\n" + "\n".join(describe_post(p) for p in rated.head(3).to_dict("records")))
    lines.append("Weakest posts:\n" + "\n".join(describe_post(p) for p in rated.tail(3).to_dict("records")))
    lines.append("Most recent posts (newest first):\n" + "\n".join(
        describe_post(p) for p in df.sort_values("posted_date", ascending=False).head(5).to_dict("records")))
    c = period_comparison(df)
    lines.append(f"Last 30 days to {c['end']}: {c['recent']['posts']} posts, mean rate {c['recent']['avg_rate']}%. "
                 f"Previous 30 days: {c['previous']['posts']} posts, mean rate {c['previous']['avg_rate']}%.")
    return "\n".join(lines)
