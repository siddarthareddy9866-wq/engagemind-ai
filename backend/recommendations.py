"""Content generation and the with/without memory comparison."""
from .agent import run_request
from .models import AgentResult

CONTENT_KEYS = """{"title": "short title",
"sections": [{"heading": "...", "body": "markdown"}], "hashtags": ["#..."],
"rationale": "why this fits, citing DATA", "memory_refs": [{"ref": "M1", "influence": "..."}]}"""

PLAN_KEYS = """{"campaign_title": "...", "summary": "2-3 sentences", "format": "main content format",
"topic": "main topic", "platform": "main platform", "hook": "opening line",
"actions": ["3-5 steps"], "rationale": "evidence behind the choice",
"memory_refs": [{"ref": "M1", "influence": "how it changed the plan"}]}"""

PLAN_FIELDS = [("format", "Format"), ("topic", "Topic"), ("platform", "Platform"),
               ("campaign_title", "Campaign title"), ("hook", "Opening hook")]


def generate_content(business: dict, options: dict, use_memory: bool = True, llm=None, memory=None) -> AgentResult:
    request = (f"Create: {options['content_type']}. Domain: {options['domain']}. Platform: {options['platform']}. "
               f"Audience: {options['audience']}. Format: {options['content_format']}. Tone: {options['tone']}. "
               f"Goal: {options['goal']}. Extra notes: {options.get('notes') or 'none'}.")
    query = (f"What performed well or badly for {options['content_format']} content on {options['platform']}? "
             f"Lessons about {options['goal']} and audience {options['audience']}. {options.get('notes', '')}")
    return run_request(business, request, CONTENT_KEYS, use_memory, query, llm, memory, source="content")


def compare(business: dict, request: str, llm=None, memory=None) -> tuple[AgentResult, AgentResult]:
    """Same business data, same request, same model settings. Only memory differs."""
    query = (f"{request} What worked, what did not, confirmed lessons and campaign results "
             f"for this business on {business['platforms']}.")
    without = run_request(business, request, PLAN_KEYS, False, query, llm, memory, save=False)
    with_memory = run_request(business, request, PLAN_KEYS, True, query, llm, memory, source="comparison")
    return without, with_memory


def plan_differences(without: dict, with_memory: dict) -> list[dict]:
    """A plain field-by-field diff; no AI judges which side is better."""
    rows = []
    for key, label in PLAN_FIELDS:
        a, b = str(without.get(key, "")).strip(), str(with_memory.get(key, "")).strip()
        rows.append({"Field": label, "Without memory": a, "With memory": b,
                     "Changed": "No" if a.lower() == b.lower() else "Yes"})
    return rows
