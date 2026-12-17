"""Calls the REAL services. Skipped unless keys are present. Uses a little credit."""
import uuid

import pytest

from backend.config import get_settings
from backend.groq_service import GroqService
from backend.hindsight_service import HindsightService

settings = get_settings()


@pytest.mark.skipif(not settings.hindsight_api_key, reason="HINDSIGHT_API_KEY not set")
def test_live_hindsight():
    service = HindsightService()
    a, b = (f"engagemind-test-{uuid.uuid4().hex[:10]}" for _ in range(2))
    try:
        service.check()
        for bank, word in [(a, "pineapple carousels"), (b, "walnut videos")]:
            service.ensure_bank(bank)
            service.retain(bank, [{"content": f"Our audience responded strongly to {word}.", "document_id": "d1"}])
        found = " ".join(m["text"].lower() for m in service.recall(a, "What did the audience respond to?"))
        assert "pineapple" in found and "walnut" not in found
        assert service.reflect(a, "What does the audience like?")["text"]
    finally:
        service.delete_bank(a)
        service.delete_bank(b)


@pytest.mark.skipif(not settings.groq_api_key, reason="GROQ_API_KEY not set")
def test_live_groq():
    assert "ok" in GroqService().complete_json("Reply in JSON.", 'Return {"ok": true} as JSON.')
