"""Shared constants and simple data classes."""
from dataclasses import dataclass, field

PLATFORMS = ["Instagram", "LinkedIn"]
FORMATS = ["Image", "Video", "Carousel", "Text"]
INDUSTRIES = [
    "Education and EdTech", "Food and restaurants", "Fashion and clothing",
    "Technology and startups", "Fitness and wellness", "Travel and tourism",
    "Beauty and skincare",
]
TONES = ["Friendly", "Professional", "Playful", "Inspirational", "Informative", "Bold"]
METRICS = ["likes", "comments", "shares", "reach", "impressions"]
CONTENT_TYPES = [
    "Post ideas", "Captions", "Headlines", "Hashtags", "Content calendar",
    "Campaign ideas", "Carousel outline", "Reel / short video script",
]


@dataclass
class AgentResult:
    """Outcome of one AI request.

    memory_mode is one of:
      used        - Hindsight returned memories and they were given to the model
      off         - the user asked for no memory, so Hindsight was not called
      empty       - Hindsight answered but had nothing relevant
      unavailable - Hindsight could not be reached or is not configured
    """
    ok: bool
    memory_mode: str
    data: dict = field(default_factory=dict)
    memories: list = field(default_factory=list)
    influences: list = field(default_factory=list)
    error: str = ""
    memory_error: str = ""
