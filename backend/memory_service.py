"""Turns business data into experiences and keeps Hindsight in step with SQLite."""
import hashlib

import pandas as pd

from . import database as db
from .engagement import MIN_GROUP, patterns, to_frame
from .hindsight_service import HindsightService, MemoryUnavailable, bank_id_for

STRONG, WEAK = 1.3, 0.7  # a post is notable if 30% above / below the business average
BATCH = 4


def _item(doc_id: str, label: str, kind: str, content: str, when: str | None = None) -> dict:
    return {"document_id": doc_id, "case_label": label, "kind": kind, "content": content, "when": when}


def post_experience(p: dict, avg: float) -> dict:
    day = pd.to_datetime(p["posted_date"]).date().isoformat()
    verdict = "performed well above" if p["rate"] > avg else "performed well below"
    content = (
        f"On {day} this business published a post (format: {p['content_format']}) on {p['platform']} about "
        f"'{p['topic']}'. Caption: \"{str(p['caption'])[:200]}\". It got {int(p['likes'])} likes, "
        f"{int(p['comments'])} comments, {int(p['shares'])} shares on {int(p['reach'])} reach, an "
        f"engagement rate of {p['rate']:.2f}%, which {verdict} the business average of {avg:.2f}% "
        f"at the time of analysis. The cause is not known from these numbers.")
    return _item(f"post-{int(p['id'])}", f"Post #{int(p['id'])}", "post", content, day)


def build_experiences(business_id: int) -> list[dict]:
    """Meaningful experiences only: notable posts, group patterns and human-confirmed input."""
    df = to_frame(db.get_posts(business_id))
    rated = df.dropna(subset=["rate"])
    items = []
    if len(rated) >= 4:
        avg = float(rated["rate"].mean())
        for p in rated.to_dict("records"):
            if p["rate"] >= avg * STRONG or p["rate"] <= avg * WEAK:
                items.append(post_experience(p, avg))
        found = patterns(df)
        for row in found["strong"] + found["weak"]:
            direction = "above" if row["lift_pct"] > 0 else "below"
            content = (
                f"Observed pattern for this business: {row['dimension']} '{row['value']}' averaged "
                f"{row['avg_rate']:.2f}% engagement rate across {row['posts']} posts, "
                f"{abs(row['lift_pct']):.0f}% {direction} the overall average of {avg:.2f}%. "
                f"This is a correlation in a small sample, not proof of cause.")
            slug = "".join(c if c.isalnum() else "-" for c in str(row["value"]).lower())
            items.append(_item(f"pattern-{row['dimension']}-{slug}",
                               f"Pattern: {row['dimension']} {row['value']}", "pattern", content))
    for f in db.list_feedback(business_id):
        if f["recommendation_id"]:
            content = (f"Confirmed outcome reported by the business team on {f['created_at'][:10]} about an "
                       f"earlier AI recommendation (request: '{f['recommendation_request']}'). "
                       f"Rating: {f['rating'] or 'not rated'}. Outcome: {f['note']}")
            items.append(_item(f"outcome-{f['id']}", f"Outcome #{f['id']}", "outcome", content, f["created_at"][:10]))
        else:
            content = f"Human-confirmed lesson from the business team: {f['note']}"
            items.append(_item(f"lesson-{f['id']}", f"Lesson #{f['id']}", "lesson", content, f["created_at"][:10]))
    for c in db.list_campaigns(business_id):
        if c["result"]:
            content = (f"Campaign result recorded by the business team. Campaign: {c['name']}. "
                       f"Goal: {c['goal'] or 'not stated'}. Result: {c['result']}")
            items.append(_item(f"campaign-{c['id']}", f"Campaign #{c['id']}", "campaign", content, c["created_at"][:10]))
    return items


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def sync_plan(business_id: int) -> dict:
    """What would change in Hindsight: new/updated experiences and stale documents."""
    wanted = build_experiences(business_id)
    held = db.retained_documents(business_id)
    pending = [i for i in wanted if held.get(i["document_id"], {}).get("content_hash") != _hash(i["content"])]
    wanted_ids = {i["document_id"] for i in wanted}
    stale = [row for doc_id, row in held.items() if doc_id not in wanted_ids]
    return {"all": wanted, "pending": pending, "stale": stale}


def retain_items(business: dict, items: list[dict], service: HindsightService, progress=None) -> dict:
    """Send experiences to Hindsight in small batches and log what really happened."""
    result = {"retained": 0, "failed": 0, "error": ""}
    if not items:
        return result
    bank = bank_id_for(business)
    try:
        service.ensure_bank(bank)
    except MemoryUnavailable as exc:
        db.log_memory(business["id"], "retain", "failed", detail=str(exc))
        return {"retained": 0, "failed": len(items), "error": str(exc)}
    for start in range(0, len(items), BATCH):
        batch = items[start:start + BATCH]
        payload = []
        for i in batch:
            entry = {"content": i["content"], "document_id": i["document_id"],
                     "context": "social media performance experience",
                     "metadata": {"case_label": i["case_label"], "kind": i["kind"]},
                     "tags": [f"business:{business['bank_key']}", f"kind:{i['kind']}"]}
            if i["when"]:
                entry["timestamp"] = f"{i['when']}T12:00:00+00:00"
            payload.append(entry)
        try:
            service.retain(bank, payload)
            status, detail = "success", ""
            result["retained"] += len(batch)
        except MemoryUnavailable as exc:
            status, detail = "failed", str(exc)
            result["failed"] += len(batch)
            result["error"] = detail
        for i in batch:
            db.log_memory(business["id"], "retain", status, i["document_id"], i["case_label"],
                          i["content"], _hash(i["content"]), detail)
        if progress:
            progress(min(start + BATCH, len(items)) / len(items))
        if status == "failed":
            result["failed"] += len(items) - start - len(batch)
            break
    return result


def forget(business: dict, document_id: str, service: HindsightService) -> str:
    """Delete one document from Hindsight. Returns an error message or ''."""
    try:
        service.delete_document(bank_id_for(business), document_id)
    except MemoryUnavailable as exc:
        db.log_memory(business["id"], "delete", "failed", document_id, detail=str(exc))
        return str(exc)
    db.log_memory(business["id"], "delete", "success", document_id)
    return ""


def sync(business: dict, service: HindsightService, progress=None) -> dict:
    plan = sync_plan(business["id"])
    result = retain_items(business, plan["pending"], service, progress)
    result["removed"] = 0
    if not result["error"]:
        for row in plan["stale"]:
            error = forget(business, row["document_id"], service)
            if error:
                result["error"] = error
                break
            result["removed"] += 1
    return result


def recall(business: dict, query: str, service: HindsightService) -> list[dict]:
    """Recall for one business and record the call. Raises MemoryUnavailable."""
    try:
        memories = service.recall(bank_id_for(business), query)
    except MemoryUnavailable as exc:
        db.log_memory(business["id"], "recall", "failed", content=query, detail=str(exc))
        raise
    held = db.retained_documents(business["id"])
    for m in memories:
        m["case_label"] = (held.get(m["document_id"], {}).get("case_label")
                           or m["metadata"].get("case_label") or "Consolidated observation")
    db.log_memory(business["id"], "recall", "success", content=query, detail=f"{len(memories)} result(s)")
    return memories


def reflect(business: dict, query: str, service: HindsightService) -> dict:
    try:
        result = service.reflect(bank_id_for(business), query)
    except MemoryUnavailable as exc:
        db.log_memory(business["id"], "reflect", "failed", content=query, detail=str(exc))
        raise
    db.log_memory(business["id"], "reflect", "success", content=query, detail=result["text"])
    return result
