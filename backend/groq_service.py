"""Thin wrapper around the official Groq SDK."""
import json

import groq

from .config import get_settings


class LLMError(Exception):
    """A user-readable LLM failure. Never contains secrets."""


class GroqService:
    def __init__(self, settings=None, client=None):
        self.settings = settings or get_settings()
        self._client = client

    @property
    def configured(self) -> bool:
        return bool(self._client or self.settings.groq_api_key)

    def complete_json(self, system: str, user: str) -> dict:
        if not self.configured:
            raise LLMError("Groq is not configured. Add GROQ_API_KEY to your .env file.")
        client = self._client or groq.Groq(api_key=self.settings.groq_api_key, timeout=60, max_retries=2)
        kwargs = dict(
            model=self.settings.groq_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_object"},
            temperature=0.2, seed=7, max_completion_tokens=3000,
        )
        if self.settings.groq_model.startswith("openai/gpt-oss"):
            kwargs["reasoning_effort"] = "low"
        try:
            response = client.chat.completions.create(**kwargs)
        except groq.AuthenticationError:
            raise LLMError("Groq rejected the API key. Check GROQ_API_KEY.") from None
        except groq.RateLimitError:
            raise LLMError("Groq rate limit reached. Wait a minute and retry.") from None
        except groq.NotFoundError:
            raise LLMError(f"Model '{self.settings.groq_model}' is not available. Set GROQ_MODEL in .env.") from None
        except groq.APITimeoutError:
            raise LLMError("Groq timed out. Please retry.") from None
        except groq.APIConnectionError:
            raise LLMError("Could not connect to Groq. Check your internet connection.") from None
        except groq.APIStatusError as exc:
            raise LLMError(f"Groq returned an error (HTTP {exc.status_code}). Please retry.") from None
        try:
            data = json.loads(response.choices[0].message.content)
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, TypeError, IndexError):
            raise LLMError("The model's reply was not valid JSON. Please retry.") from None
        return data
