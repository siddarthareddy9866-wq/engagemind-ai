"""All communication with Hindsight, using the official `hindsight-client` SDK.

One memory bank per business keeps workspaces isolated: the bank id is always
derived from the business row, never typed by a user.

Every public method either returns real data from the server or raises
MemoryUnavailable. There is no local fallback.
"""
import asyncio

import aiohttp
from hindsight_client import Hindsight
from hindsight_client_api.exceptions import ApiException

from .config import get_settings

RETAIN_MISSION = (
    "Extract durable lessons about social media performance: content format, topic, platform, "
    "engagement figures, audience reactions, campaign results and lessons confirmed by the team.")
REFLECT_MISSION = (
    "You are a careful social media analyst. Separate measured results from guesses, mention "
    "small sample sizes, and never claim causation that the evidence does not show.")


class MemoryUnavailable(Exception):
    """A user-readable Hindsight failure. Never contains secrets."""


def bank_id_for(business: dict) -> str:
    return f"engagemind-{business['bank_key']}"


def _explain(exc: Exception) -> str:
    status = getattr(exc, "status", None)
    if status in (401, 403):
        return "Hindsight rejected the API key (check HINDSIGHT_API_KEY)."
    if status == 402:
        return "Hindsight reports insufficient credits."
    if status == 429:
        return "Hindsight is rate limiting requests. Wait a moment and retry."
    if status:
        return f"Hindsight returned an error (HTTP {status})."
    if isinstance(exc, asyncio.TimeoutError):
        return "Hindsight timed out. Retry in a moment."
    if isinstance(exc, (aiohttp.ClientError, OSError)):
        return "Could not connect to Hindsight. Check your internet connection and HINDSIGHT_BASE_URL."
    return f"Unexpected Hindsight error ({type(exc).__name__})."


class HindsightService:
    def __init__(self, settings=None, timeout: float = 180.0):
        self.settings = settings or get_settings()
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        local = any(h in self.settings.hindsight_base_url for h in ("localhost", "127.0.0.1"))
        return bool(self.settings.hindsight_api_key) or local

    def _run(self, operation, missing_ok=None):
        """Run `operation(client)` with a fresh client (safe with Streamlit's threads)."""
        if not self.configured:
            raise MemoryUnavailable("Hindsight is not configured. Add HINDSIGHT_API_KEY to your .env file.")

        async def go():
            client = Hindsight(base_url=self.settings.hindsight_base_url,
                               api_key=self.settings.hindsight_api_key or None,
                               timeout=self.timeout, user_agent="engagemind-ai/1.0")
            try:
                return await operation(client)
            finally:
                await client.aclose()

        try:
            return asyncio.run(go())
        except ApiException as exc:
            if exc.status == 404 and missing_ok is not None:
                return missing_ok
            raise MemoryUnavailable(_explain(exc)) from None
        except Exception as exc:  # network / timeout / unexpected
            raise MemoryUnavailable(_explain(exc)) from None

    def check(self) -> None:
        """Verify that the server is reachable AND accepts the key."""
        self._run(lambda c: c.banks.list_banks(_request_timeout=20))

    def ensure_bank(self, bank_id: str) -> None:
        self._run(lambda c: c.acreate_bank(bank_id, retain_mission=RETAIN_MISSION,
                                           reflect_mission=REFLECT_MISSION))

    def retain(self, bank_id: str, items: list[dict]) -> None:
        """RETAIN. Synchronous on the server, so success means the items were processed."""
        response = self._run(lambda c: c.aretain_batch(bank_id, items, retain_async=False))
        if not response.success:
            raise MemoryUnavailable("Hindsight did not confirm the retain operation.")

    def recall(self, bank_id: str, query: str) -> list[dict]:
        """RECALL relevant experiences for this bank."""
        response = self._run(lambda c: c.arecall(bank_id, query, budget="mid", max_tokens=2500), missing_ok=False)
        if response is False:  # bank does not exist yet
            return []
        return [{"id": r.id, "text": r.text, "type": r.type or "memory",
                 "document_id": r.document_id or "", "when": r.occurred_start or r.mentioned_at or "",
                 "metadata": r.metadata or {}} for r in response.results]

    def reflect(self, bank_id: str, query: str) -> dict:
        """REFLECT: Hindsight reasons over the bank and returns its own answer."""
        response = self._run(lambda c: c.areflect(bank_id, query, budget="low", include_facts=True),
                             missing_ok=False)
        if response is False:
            return {"text": "", "facts": []}
        facts = (response.based_on.memories or []) if response.based_on else []
        return {"text": response.text,
                "facts": [{"text": f.text, "type": f.type or "memory", "document_id": f.document_id or ""}
                          for f in facts]}

    def list_memories(self, bank_id: str, limit: int = 100) -> dict:
        response = self._run(lambda c: c.alist_memories(bank_id, limit=limit), missing_ok=False)
        if response is False:
            return {"total": 0, "items": []}
        items = [i if isinstance(i, dict) else i.to_dict() for i in response.items]
        return {"total": response.total, "items": items}

    def delete_document(self, bank_id: str, document_id: str) -> None:
        self._run(lambda c: c.documents.delete_document(bank_id, document_id), missing_ok=True)

    def delete_bank(self, bank_id: str) -> None:
        self._run(lambda c: c.adelete_bank(bank_id), missing_ok=True)
