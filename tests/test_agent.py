from backend import database as db
from backend.agent import ANSWER_KEYS, ask, valid_influences
from backend.config import Settings
from backend.groq_service import GroqService, LLMError
from backend.hindsight_service import HindsightService
from backend.recommendations import compare, generate_content, plan_differences
from conftest import make_post
from fakes import FakeLLM

NO_KEYS = Settings("", "openai/gpt-oss-120b", "", "https://api.hindsight.ai", "")


def test_recommendation_uses_business_data_and_is_saved(business):
    db.add_post(business["id"], make_post(caption="unique-caption-123"))
    llm = FakeLLM({"answer": "ok", "memory_refs": [{"ref": "M1", "influence": "invented"}]})
    result = ask(business, "What next?", use_memory=False, llm=llm)
    assert result.ok and result.memory_mode == "off"
    assert "unique-caption-123" in llm.prompts[0] and "MEMORIES" not in llm.prompts[0]
    assert "Test Co" not in llm.prompts[0]      # business name is not sent
    assert result.influences == []              # cannot cite memories that were never recalled
    assert len(db.list_recommendations(business["id"])) == 1


def test_memory_unavailable_is_labelled_not_faked(business):
    result = ask(business, "What next?", True, FakeLLM({"answer": "ok"}), HindsightService(NO_KEYS))
    assert result.ok and result.memory_mode == "unavailable" and result.memories == []
    assert "not configured" in result.memory_error


def test_llm_failure_and_missing_key(business):
    result = ask(business, "q", False, FakeLLM(fail=True))
    assert not result.ok and "timed out" in result.error
    assert db.list_recommendations(business["id"]) == []
    try:
        GroqService(NO_KEYS).complete_json(ANSWER_KEYS, "x")
        raise AssertionError("expected LLMError")
    except LLMError as exc:
        assert "GROQ_API_KEY" in str(exc)


def test_influence_filtering():
    memories = [{"text": "a"}]
    refs = {"memory_refs": [{"ref": "[M1]"}, {"ref": "M2"}, {"ref": "M0"}, "junk", {"ref": "M1"}]}
    assert [i["ref"] for i in valid_influences(refs, memories)] == ["M1"]
    assert valid_influences({"memory_refs": "M1"}, memories) == []


def test_content_and_comparison_without_hindsight(business):
    offline = HindsightService(NO_KEYS)
    options = {"content_type": "Captions", "domain": "Tech", "platform": "Instagram", "audience": "devs",
               "content_format": "Image", "tone": "Bold", "goal": "signups"}
    assert generate_content(business, options, True, FakeLLM({"title": "t"}), offline).memory_mode == "unavailable"
    llm = FakeLLM({"format": "Video", "topic": "x"})
    without, with_memory = compare(business, "next campaign", llm, offline)
    assert llm.prompts[0] == llm.prompts[1]     # identical when nothing can be recalled
    assert all(r["Changed"] == "No" for r in plan_differences(without.data, with_memory.data))
