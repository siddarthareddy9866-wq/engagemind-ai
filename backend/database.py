"""SQLite storage for structured application data.

SQLite holds business records. It is NOT the agent's memory: experience memory
lives in Hindsight (see hindsight_service.py). The memory_log table is only an
audit trail of the calls made to Hindsight.
"""
import json
import sqlite3
import uuid
import hashlib
import secrets
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .config import get_settings
from .models import FORMATS, METRICS, PLATFORMS

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS businesses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bank_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    industry TEXT NOT NULL,
    description TEXT DEFAULT '',
    audience TEXT DEFAULT '',
    platforms TEXT DEFAULT '',
    goals TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    owner_user_id INTEGER REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    posted_date TEXT NOT NULL,
    platform TEXT NOT NULL,
    content_format TEXT NOT NULL,
    topic TEXT NOT NULL,
    caption TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS engagement_metrics (
    post_id INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
    likes INTEGER, comments INTEGER, shares INTEGER, reach INTEGER, impressions INTEGER
);
CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    source TEXT NOT NULL,
    request TEXT NOT NULL,
    response TEXT NOT NULL,
    memory_mode TEXT NOT NULL,
    memories TEXT DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    goal TEXT DEFAULT '',
    result TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    recommendation_id INTEGER REFERENCES recommendations(id) ON DELETE SET NULL,
    rating TEXT DEFAULT '',
    note TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memory_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    operation TEXT NOT NULL,
    status TEXT NOT NULL,
    document_id TEXT DEFAULT '',
    case_label TEXT DEFAULT '',
    content TEXT DEFAULT '',
    content_hash TEXT DEFAULT '',
    detail TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS demo_records (
    business_id INTEGER PRIMARY KEY REFERENCES businesses(id) ON DELETE CASCADE,
    demo_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_posts_business ON posts(business_id);
CREATE INDEX IF NOT EXISTS idx_log_business ON memory_log(business_id);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def connect(db_path: str | None = None):
    path = db_path or get_settings().db_path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | None = None) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        columns = {r[1] for r in conn.execute("PRAGMA table_info(businesses)")}
        if "owner_user_id" not in columns:
            conn.execute("ALTER TABLE businesses ADD COLUMN owner_user_id INTEGER REFERENCES users(id) ON DELETE CASCADE")


def _query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def _execute(sql: str, params: tuple = ()) -> int:
    with connect() as conn:
        return conn.execute(sql, params).lastrowid




# ---------------- authentication ----------------
def _password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)
    return f"{salt.hex()}${digest.hex()}"


def register_user(name: str, email: str, password: str) -> int:
    name, email = name.strip(), email.strip().lower()
    if len(name) < 2:
        raise ValueError("Enter your name (at least 2 characters).")
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise ValueError("Enter a valid email address.")
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")
    try:
        with connect() as conn:
            user_id = conn.execute(
                "INSERT INTO users (name,email,password_hash,created_at) VALUES (?,?,?,?)",
                (name[:100], email, _password_hash(password), now())
            ).lastrowid
            # Existing local workspaces belong to the first account created during upgrade.
            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1:
                conn.execute("UPDATE businesses SET owner_user_id=? WHERE owner_user_id IS NULL", (user_id,))
            return user_id
    except sqlite3.IntegrityError:
        raise ValueError("An account with this email already exists. Please log in.") from None


def authenticate_user(email: str, password: str) -> dict | None:
    rows = _query("SELECT * FROM users WHERE email=? COLLATE NOCASE", (email.strip(),))
    if not rows:
        return None
    user = rows[0]
    try:
        salt_hex, _ = user["password_hash"].split("$", 1)
        if secrets.compare_digest(_password_hash(password, bytes.fromhex(salt_hex)), user["password_hash"]):
            return {"id": user["id"], "name": user["name"], "email": user["email"]}
    except (ValueError, TypeError):
        return None
    return None


# ---------------- businesses ----------------
def _clean_profile(p: dict) -> dict:
    name, industry = str(p.get("name", "")).strip(), str(p.get("industry", "")).strip()
    if not name or not industry:
        raise ValueError("Business name and industry are required.")
    platforms = [x for x in p.get("platforms", []) if x in PLATFORMS]
    if not platforms:
        raise ValueError("Select at least one social platform.")
    return {
        "name": name[:120], "industry": industry[:120],
        "description": str(p.get("description", "")).strip()[:1500],
        "audience": str(p.get("audience", "")).strip()[:800],
        "platforms": ",".join(platforms),
        "goals": str(p.get("goals", "")).strip()[:800],
    }


def create_business(profile: dict, owner_user_id: int | None = None) -> int:
    p = _clean_profile(profile)
    # A random key (not the row id) names the Hindsight bank, so a re-created
    # database can never pick up another business's old memories.
    return _execute(
        "INSERT INTO businesses (bank_key,name,industry,description,audience,platforms,goals,created_at,owner_user_id)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (uuid.uuid4().hex[:16], p["name"], p["industry"], p["description"],
         p["audience"], p["platforms"], p["goals"], now(), owner_user_id))


def update_business(business_id: int, profile: dict) -> None:
    p = _clean_profile(profile)
    _execute("UPDATE businesses SET name=?,industry=?,description=?,audience=?,platforms=?,goals=? WHERE id=?",
             (p["name"], p["industry"], p["description"], p["audience"], p["platforms"], p["goals"], business_id))


def delete_business(business_id: int) -> None:
    _execute("DELETE FROM businesses WHERE id=?", (business_id,))


def list_businesses(user_id: int | None = None) -> list[dict]:
    if user_id is None:
        return _query("SELECT * FROM businesses ORDER BY id")
    return _query("SELECT * FROM businesses WHERE owner_user_id=? OR owner_user_id IS NULL ORDER BY id", (user_id,))


def get_business(business_id: int) -> dict | None:
    rows = _query("SELECT * FROM businesses WHERE id=?", (business_id,))
    return rows[0] if rows else None


# ---------------- posts ----------------
def _clean_post(p: dict) -> dict:
    if p.get("platform") not in PLATFORMS:
        raise ValueError("Platform must be Instagram or LinkedIn.")
    if p.get("content_format") not in FORMATS:
        raise ValueError("Format must be Image, Video, Carousel or Text.")
    topic = str(p.get("topic", "")).strip()
    if not topic:
        raise ValueError("Topic is required.")
    try:
        day = datetime.strptime(str(p.get("posted_date", "")), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Posting date must be a valid date (YYYY-MM-DD).") from None
    clean = {"posted_date": day.isoformat(), "platform": p["platform"],
             "content_format": p["content_format"], "topic": topic[:80],
             "caption": str(p.get("caption", "") or "").strip()[:2200]}
    for m in METRICS:
        value = p.get(m)
        if value is None or value != value:  # None or NaN means "not recorded"
            clean[m] = None
        elif float(value) < 0 or float(value) != int(float(value)):
            raise ValueError(f"{m.title()} must be a whole number of 0 or more.")
        else:
            clean[m] = int(float(value))
    return clean


def add_post(business_id: int, post: dict) -> int:
    p = _clean_post(post)
    with connect() as conn:
        post_id = conn.execute(
            "INSERT INTO posts (business_id,posted_date,platform,content_format,topic,caption,created_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (business_id, p["posted_date"], p["platform"], p["content_format"], p["topic"], p["caption"], now()),
        ).lastrowid
        conn.execute("INSERT INTO engagement_metrics VALUES (?,?,?,?,?,?)",
                     (post_id, *[p[m] for m in METRICS]))
    return post_id


def update_post(business_id: int, post_id: int, post: dict) -> None:
    p = _clean_post(post)
    with connect() as conn:
        cur = conn.execute(
            "UPDATE posts SET posted_date=?,platform=?,content_format=?,topic=?,caption=? WHERE id=? AND business_id=?",
            (p["posted_date"], p["platform"], p["content_format"], p["topic"], p["caption"], post_id, business_id))
        if cur.rowcount != 1:
            raise ValueError("That post does not belong to this workspace.")
        conn.execute("UPDATE engagement_metrics SET likes=?,comments=?,shares=?,reach=?,impressions=? WHERE post_id=?",
                     (*[p[m] for m in METRICS], post_id))


def delete_post(business_id: int, post_id: int) -> None:
    _execute("DELETE FROM posts WHERE id=? AND business_id=?", (post_id, business_id))


def get_posts(business_id: int) -> list[dict]:
    return _query(
        "SELECT p.*, m.likes, m.comments, m.shares, m.reach, m.impressions FROM posts p "
        "JOIN engagement_metrics m ON m.post_id=p.id WHERE p.business_id=? ORDER BY p.posted_date, p.id",
        (business_id,))


# ---------------- recommendations, feedback, campaigns ----------------
def save_recommendation(business_id, source, request, response: dict, memory_mode, memories: list) -> int:
    return _execute(
        "INSERT INTO recommendations (business_id,source,request,response,memory_mode,memories,created_at)"
        " VALUES (?,?,?,?,?,?,?)",
        (business_id, source, request, json.dumps(response), memory_mode, json.dumps(memories), now()))


def list_recommendations(business_id: int, limit: int = 20) -> list[dict]:
    return _query("SELECT * FROM recommendations WHERE business_id=? ORDER BY id DESC LIMIT ?",
                  (business_id, limit))


def add_feedback(business_id: int, note: str, rating: str = "", recommendation_id: int | None = None) -> int:
    note = note.strip()
    if len(note) < 10:
        raise ValueError("Please describe the lesson or outcome in at least 10 characters.")
    if recommendation_id and not _query("SELECT 1 FROM recommendations WHERE id=? AND business_id=?",
                                        (recommendation_id, business_id)):
        raise ValueError("That recommendation does not belong to this workspace.")
    return _execute(
        "INSERT INTO feedback (business_id,recommendation_id,rating,note,created_at) VALUES (?,?,?,?,?)",
        (business_id, recommendation_id, rating, note[:1000], now()))


def list_feedback(business_id: int) -> list[dict]:
    return _query(
        "SELECT f.*, r.request AS recommendation_request FROM feedback f "
        "LEFT JOIN recommendations r ON r.id=f.recommendation_id WHERE f.business_id=? ORDER BY f.id",
        (business_id,))


def add_campaign(business_id: int, name: str, goal: str, result: str) -> int:
    if not name.strip():
        raise ValueError("Campaign name is required.")
    return _execute("INSERT INTO campaigns (business_id,name,goal,result,created_at) VALUES (?,?,?,?,?)",
                    (business_id, name.strip()[:120], goal.strip()[:500], result.strip()[:1000], now()))


def list_campaigns(business_id: int) -> list[dict]:
    return _query("SELECT * FROM campaigns WHERE business_id=? ORDER BY id", (business_id,))


# ---------------- memory audit log ----------------
def log_memory(business_id, operation, status, document_id="", case_label="", content="",
               content_hash="", detail="") -> None:
    _execute(
        "INSERT INTO memory_log (business_id,operation,status,document_id,case_label,content,content_hash,detail,created_at)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (business_id, operation, status, document_id, case_label, content, content_hash, detail, now()))


def memory_logs(business_id: int, limit: int = 500) -> list[dict]:
    return _query("SELECT * FROM memory_log WHERE business_id=? ORDER BY id DESC LIMIT ?", (business_id, limit))


def retained_documents(business_id: int) -> dict[str, dict]:
    """Documents currently held in Hindsight according to successful calls."""
    rows = _query("SELECT * FROM memory_log WHERE business_id=? AND status='success' "
                  "AND operation IN ('retain','delete') ORDER BY id", (business_id,))
    current: dict[str, dict] = {}
    for row in rows:
        if row["operation"] == "retain":
            current[row["document_id"]] = row
        else:
            current.pop(row["document_id"], None)
    return current


# ---------------- demo records ----------------
def mark_demo(business_id: int, demo_key: str) -> None:
    _execute("INSERT INTO demo_records VALUES (?,?,?)", (business_id, demo_key, now()))


def demo_map() -> dict[str, int]:
    return {r["demo_key"]: r["business_id"] for r in _query("SELECT * FROM demo_records")}
