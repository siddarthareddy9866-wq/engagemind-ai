"""Hindsight integration, run with the real SDK against a LOCAL STUB server.

Passing these does not prove that Hindsight Cloud works; see test_live.py.
"""
import pytest

import stub_hindsight
from backend import database as db
from backend import memory_service
from backend.config import Settings
from backend.hindsight_service import HindsightService, MemoryUnavailable, bank_id_for
from backend.recommendations import compare
from backend.sample_data import load_demo_data
from fakes import FakeLLM


def settings(url, key=stub_hindsight.API_KEY):
    return Settings("", "m", key, url, "")


@pytest.fixture
def url():
    stub_hindsight.BANKS.clear()
    server = stub_hindsight.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def demo():
    load_demo_data()
    ids = db.demo_map()
    return db.get_business(ids["tech"]), db.get_business(ids["food"])


def test_retain_recall_reflect_and_isolation(url, demo):
    tech, food = demo
    service = HindsightService(settings(url))
    service.check()
    assert memory_service.recall(tech, "anything", service) == []        # no bank yet
    done = memory_service.sync(tech, service)
    assert done["retained"] > 5 and not done["error"]
    memory_service.sync(food, service)

    memories = memory_service.recall(tech, "developers code snippets", service)
    assert memories and any("code snippets" in m["text"] for m in memories)
    assert all("dosa" not in m["text"] and "weekend table" not in m["text"] for m in memories)
    food_memories = memory_service.recall(food, "developers code snippets", service)
    assert all("code snippets" not in m["text"] for m in food_memories)
    assert bank_id_for(tech) != bank_id_for(food)

    assert memory_service.reflect(tech, "patterns?", service)["facts"]
    assert service.list_memories(bank_id_for(tech))["total"] == done["retained"]
    assert memory_service.sync_plan(tech["id"])["pending"] == []         # nothing sent twice
    assert memory_service.sync(tech, service)["retained"] == 0


def test_stale_documents_are_removed(url, demo):
    tech, _ = demo
    service = HindsightService(settings(url))
    memory_service.sync(tech, service)
    for doc_id in [d for d in db.retained_documents(tech["id"]) if d.startswith("post-")][:1]:
        db.delete_post(tech["id"], int(doc_id.split("-")[1]))
        assert memory_service.sync(tech, service)["removed"] >= 1
        assert doc_id not in stub_hindsight.BANKS[bank_id_for(tech)]
    service.delete_bank(bank_id_for(tech))
    assert bank_id_for(tech) not in stub_hindsight.BANKS


def test_before_and_after_comparison(url, demo):
    tech, _ = demo
    service = HindsightService(settings(url))
    memory_service.sync(tech, service)
    llm = FakeLLM({"format": "Video", "memory_refs": [{"ref": "M1", "influence": "used"}]})
    without, with_memory = compare(tech, "Suggest our next social media campaign.", llm, service)
    assert without.memory_mode == "off" and without.memories == [] and without.influences == []
    assert with_memory.memory_mode == "used" and with_memory.influences
    assert "MEMORIES" not in llm.prompts[0] and "MEMORIES" in llm.prompts[1]
    assert llm.prompts[1].split("MEMORIES")[0] == llm.prompts[0].split("REQUEST")[0]


def test_failures_are_reported_never_faked(url, demo):
    tech, _ = demo
    wrong = HindsightService(settings(url, "wrong"))
    with pytest.raises(MemoryUnavailable, match="API key"):
        wrong.check()
    done = memory_service.sync(tech, wrong)
    assert done["retained"] == 0 and done["failed"] > 0
    assert db.retained_documents(tech["id"]) == {}
    down = HindsightService(settings("http://127.0.0.1:1"), timeout=3)
    with pytest.raises(MemoryUnavailable, match="connect"):
        memory_service.recall(tech, "q", down)
    assert db.memory_logs(tech["id"])[0]["status"] == "failed"
