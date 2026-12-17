"""A scripted LLM for tests (no network)."""
from backend.groq_service import LLMError


class FakeLLM:
    configured = True

    def __init__(self, reply=None, fail=False):
        self.reply, self.fail, self.prompts = reply or {}, fail, []

    def complete_json(self, system, user):
        self.prompts.append(user)
        if self.fail:
            raise LLMError("Groq timed out. Please retry.")
        return dict(self.reply)
