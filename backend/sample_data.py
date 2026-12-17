"""SYNTHETIC demonstration data. None of these businesses or numbers are real."""
import pandas as pd

from . import database as db
from .config import ROOT

SAMPLE_CSV = ROOT / "data" / "sample_posts.csv"

DEMO_BUSINESSES = {
    "tech": {"name": "NimbusStack (demo)", "industry": "Technology and startups",
             "description": "A fictional startup selling a developer tool for monitoring small cloud apps.",
             "audience": "Indie developers, CS students and small engineering teams",
             "platforms": ["Instagram", "LinkedIn"], "goals": "Grow sign-ups for the free tier and build trust"},
    "education": {"name": "BrightPath Academy (demo)", "industry": "Education and EdTech",
                  "description": "A fictional online coaching platform for school and entrance exams.",
                  "audience": "Students aged 16-21 and their parents",
                  "platforms": ["Instagram", "LinkedIn"], "goals": "Increase course enquiries"},
    "food": {"name": "Saffron Table (demo)", "industry": "Food and restaurants",
             "description": "A fictional family restaurant serving regional Indian food.",
             "audience": "Local families and young professionals",
             "platforms": ["Instagram"], "goals": "Increase weekend reservations"},
    "fashion": {"name": "Loom & Lane (demo)", "industry": "Fashion and clothing",
                "description": "A fictional small-batch clothing label using handwoven fabrics.",
                "audience": "Style-conscious adults aged 22-35",
                "platforms": ["Instagram", "LinkedIn"], "goals": "Grow online store visits"},
}

# Illustrative team notes. They are NOT derivable from the metrics, so only memory carries them.
DEMO_LESSONS = {
    "tech": ["Developers at our campus meetup said they save posts that include real code snippets "
             "and ignore posts that only list features.",
             "Our discount-led promotions drew sign-ups that mostly never activated; the team decided "
             "not to lead campaigns with discounts."],
    "education": ["Parents told counsellors that short student success walkthroughs built more trust than offer posters."],
    "food": ["Guests said behind-the-kitchen videos made them curious enough to book a weekend table."],
    "fashion": ["Customers asked for styling ideas showing one piece worn three ways."],
}
DEMO_CAMPAIGNS = {
    "tech": ("Launch-week countdown", "Drive free-tier sign-ups",
             "Daily countdown graphics got little discussion; the one live debugging walkthrough produced "
             "most of the replies and questions that week."),
}


def load_demo_data() -> int:
    """Create any missing demo workspaces. Returns how many were created."""
    frame = pd.read_csv(SAMPLE_CSV, keep_default_na=False)
    existing, created = db.demo_map(), 0
    for key, profile in DEMO_BUSINESSES.items():
        if key in existing:
            continue
        business_id = db.create_business(profile)
        for row in frame[frame["business"] == key].to_dict("records"):
            row.pop("business")
            db.add_post(business_id, row)
        for lesson in DEMO_LESSONS.get(key, []):
            db.add_feedback(business_id, lesson)
        if key in DEMO_CAMPAIGNS:
            db.add_campaign(business_id, *DEMO_CAMPAIGNS[key])
        db.mark_demo(business_id, key)
        created += 1
    return created
