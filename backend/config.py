"""Settings read from environment variables / the .env file."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    groq_api_key: str
    groq_model: str
    hindsight_api_key: str
    hindsight_base_url: str
    db_path: str


def _secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    return "" if value.startswith("your_") else value  # ignore .env.example placeholders


def get_settings() -> Settings:
    return Settings(
        groq_api_key=_secret("GROQ_API_KEY"),
        groq_model=os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-120b",
        hindsight_api_key=_secret("HINDSIGHT_API_KEY"),
        hindsight_base_url=os.getenv("HINDSIGHT_BASE_URL", "").strip() or "https://api.hindsight.ai",
        db_path=os.getenv("ENGAGEMIND_DB", "").strip() or str(ROOT / "data" / "engagemind.db"),
    )
