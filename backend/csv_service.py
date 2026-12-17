"""CSV template, validation and import."""
import io
from datetime import date, datetime

import pandas as pd

from . import database as db
from .models import FORMATS, METRICS, PLATFORMS

REQUIRED = ["posted_date", "platform", "content_format", "topic"]
COLUMNS = [*REQUIRED, "caption", *METRICS]
MAX_BYTES, MAX_ROWS = 2_000_000, 2000
DATE_FORMATS = ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"]


def template_csv() -> str:
    return (",".join(COLUMNS) + "\n"
            "2026-11-02,Instagram,Carousel,Educational,5 things to check before you buy,120,14,22,2400,3100\n"
            "2026-11-05,LinkedIn,Text,Announcement,We are hiring,48,6,2,1500,1900\n")


def _parse_date(text: str) -> str:
    for fmt in DATE_FORMATS:
        try:
            day = datetime.strptime(text, fmt).date()
        except ValueError:
            continue
        if day > date.today():
            raise ValueError(f"date {text} is in the future")
        return day.isoformat()
    raise ValueError(f"'{text}' is not a date (use YYYY-MM-DD or DD-MM-YYYY)")


def _parse_number(text: str, name: str) -> int | None:
    text = text.replace(",", "").strip()
    if not text:
        return None
    try:
        value = float(text)
        if value < 0 or value != int(value):
            raise ValueError
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a whole number of 0 or more, got '{text}'") from None
    return int(value)


def parse_csv(raw: bytes) -> dict:
    """Return {"rows": valid posts, "errors": [...], "warnings": [...]}."""
    result = {"rows": [], "errors": [], "warnings": []}
    if len(raw) > MAX_BYTES:
        result["errors"].append("File is larger than 2 MB.")
        return result
    try:
        df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, encoding="utf-8-sig",
                         index_col=False)
    except Exception:
        result["errors"].append("Could not read the file. Save it as a UTF-8 CSV and try again.")
        return result
    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        result["errors"].append("Missing required column(s): " + ", ".join(missing))
        return result
    if "business" in df.columns and df["business"].nunique() > 1:
        result["errors"].append("This file mixes several businesses. Upload one business's posts at a time.")
        return result
    if df.empty or len(df) > MAX_ROWS:
        result["errors"].append("The file has no data rows." if df.empty else f"More than {MAX_ROWS} rows.")
        return result
    absent = [m for m in METRICS if m not in df.columns]
    if absent:
        result["warnings"].append("Columns not present (left blank): " + ", ".join(absent))
    platforms = {p.lower(): p for p in PLATFORMS}
    formats = {f.lower(): f for f in FORMATS}
    incomplete = 0
    for line, row in enumerate(df.to_dict("records"), start=2):  # line 1 is the header
        try:
            get = lambda key: str(row.get(key, "") or "").strip()
            platform, fmt = platforms.get(get("platform").lower()), formats.get(get("content_format").lower())
            if not platform:
                raise ValueError(f"platform must be Instagram or LinkedIn, got '{get('platform')}'")
            if not fmt:
                raise ValueError(f"content_format must be one of {', '.join(FORMATS)}")
            if not get("topic"):
                raise ValueError("topic is empty")
            post = {"posted_date": _parse_date(get("posted_date")), "platform": platform,
                    "content_format": fmt, "topic": get("topic"), "caption": get("caption")}
            for m in METRICS:
                post[m] = _parse_number(get(m), m)
            incomplete += any(post[m] is None for m in ["likes", "comments", "shares", "reach"])
            result["rows"].append(post)
        except ValueError as exc:
            result["errors"].append(f"Row {line}: {exc}")
    if incomplete:
        result["warnings"].append(f"{incomplete} row(s) lack likes, comments, shares or reach, "
                                  "so no engagement rate will be calculated for them.")
    return result


def _key(p: dict) -> tuple:
    return (p["posted_date"], p["platform"], p["content_format"],
            p["topic"].strip().lower()[:80], (p.get("caption") or "").strip()[:2200])


def import_rows(business_id: int, rows: list[dict]) -> tuple[int, int]:
    """Insert rows, skipping exact duplicates. Returns (added, skipped)."""
    seen = {_key(p) for p in db.get_posts(business_id)}
    added = skipped = 0
    for row in rows:
        if _key(row) in seen:
            skipped += 1
            continue
        db.add_post(business_id, row)
        seen.add(_key(row))
        added += 1
    return added, skipped
