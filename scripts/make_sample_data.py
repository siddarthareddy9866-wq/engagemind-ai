"""Regenerates data/sample_posts.csv (synthetic, deterministic)."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(42)

# topic -> (format, platform bias, base engagement rate %, captions)
PLANS = {
    "tech": {
        "Educational": ("Carousel", 8.6, ["5 logging mistakes that hide real bugs", "How HTTP caching actually works",
                                           "Reading a stack trace, step by step", "Status codes every developer should know",
                                           "A beginner's map of cloud monitoring"]),
        "Product announcement": ("Image", 3.9, ["NimbusStack 2.0 is here", "New: Slack alerts", "Dark mode has landed",
                                                "Introducing team workspaces"]),
        "Promotion": ("Image", 2.1, ["40% off Pro this week only", "Upgrade today and save", "Year-end offer ends Friday",
                                     "Refer a friend, get a month free"]),
        "Tutorial": ("Video", 7.1, ["Add monitoring to a Flask app in 60 seconds", "Debugging a slow API, live",
                                    "Set your first alert in 45 seconds", "Trace a memory leak quickly"]),
    },
    "education": {
        "Study tips": ("Carousel", 7.8, ["The 25-minute focus method", "How to revise a chapter in one evening",
                                          "Mistake notebook: how to start", "Plan your mock-test week"]),
        "Success story": ("Video", 8.9, ["How Aanya improved her mock scores", "A topper's daily timetable",
                                          "From average to confident in maths", "Meet our scholarship learners"]),
        "Course offer": ("Image", 2.6, ["Admissions open for the new batch", "Early-bird fee ends soon",
                                         "Free demo class this Sunday", "Crash course registrations open"]),
        "Exam update": ("Text", 5.0, ["Entrance exam dates announced", "Syllabus change you should know",
                                       "Admit card checklist", "Result day guidance"]),
    },
    "food": {
        "Behind the kitchen": ("Video", 10.2, ["Watch our dosa batter rest overnight", "Tandoor roti in 20 seconds",
                                               "Grinding today's masala", "Friday biryani dum opening"]),
        "New dish": ("Image", 6.4, ["Say hello to mango sheera", "Our winter saag is back",
                                    "New on the menu: kokum cooler", "Weekend special: stuffed kulcha"]),
        "Offer": ("Image", 3.0, ["Flat 15% off on weekday lunch", "Family combo this week",
                                 "Free dessert on orders above 999", "Happy hour thalis"]),
        "Guest moments": ("Carousel", 7.3, ["Birthday tables we loved", "Sunday family lunches",
                                            "Your photos from our courtyard", "Regulars and their usual order"]),
    },
    "fashion": {
        "Styling ideas": ("Carousel", 8.1, ["One kurta, three ways", "Office to evening in two changes",
                                            "Layering handloom for winter", "Capsule wardrobe basics"]),
        "New collection": ("Image", 5.3, ["The indigo edit drops today", "Meet our linen co-ords",
                                          "Festive weaves are live", "Earth tones for December"]),
        "Sale": ("Image", 2.8, ["End of season sale", "Buy two, save more", "48-hour flash sale", "Clearance rail is open"]),
        "Maker stories": ("Video", 7.0, ["A day with our weaver in Maheshwar", "How natural dye is made",
                                         "Stitching a jacket from start to finish", "Why small batches"]),
    },
}


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "data" / "sample_posts.csv"
    rows = []
    for business, topics in PLANS.items():
        entries = [(topic, fmt, base, cap) for topic, (fmt, base, caps) in topics.items() for cap in caps]
        rng.shuffle(entries)
        for n, (topic, fmt, base, caption) in enumerate(entries):
            platform = "Instagram" if business == "food" or n % 2 == 0 else "LinkedIn"
            day = date(2026, 9, 15) + timedelta(days=round(n * 88 / (len(entries) - 1)))
            reach = rng.randint(1200, 6500)
            total = round(reach * base * rng.uniform(0.75, 1.25) / 100)
            comments, shares = round(total * rng.uniform(0.07, 0.14)), round(total * rng.uniform(0.08, 0.18))
            rows.append({"business": business, "posted_date": day.isoformat(), "platform": platform,
                         "content_format": fmt, "topic": topic, "caption": caption,
                         "likes": total - comments - shares, "comments": comments, "shares": shares,
                         "reach": reach, "impressions": round(reach * rng.uniform(1.15, 1.6))})
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic posts to {out}")


if __name__ == "__main__":
    main()
