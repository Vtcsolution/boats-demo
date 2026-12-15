"""Settings, read from the environment (and from .env when it is there). Keys are never printed, logged or sent to the browser."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _int(name: str, default: int) -> int:
    value = _get(name)
    return int(value) if value.isdigit() else default


@dataclass(frozen=True)
class Settings:
    database_url: str
    public_base_url: str
    secret_key: str            # signs the login cookie
    demo_email: str
    demo_password: str
    anthropic_api_key: str     # Claude only
    chat_model: str
    ai_replies_per_day: int
    greatodeal_whatsapp: str
    greatodeal_url: str


def settings() -> Settings:
    """Read fresh each time, so tests and the setup script see changes."""
    return Settings(
        database_url=_get("DATABASE_URL", f"sqlite:///{(ROOT / 'data' / 'demo.db').as_posix()}"),
        public_base_url=_get("PUBLIC_BASE_URL").rstrip("/"),
        secret_key=_get("SECRET_KEY"),
        demo_email=_get("DEMO_EMAIL", "sam@abudhabiboats.demo").lower(),
        demo_password=_get("DEMO_PASSWORD"),
        anthropic_api_key=_get("ANTHROPIC_API_KEY"),
        chat_model=_get("CHAT_MODEL", "claude-haiku-5-5"),
        ai_replies_per_day=_int("AI_REPLIES_PER_DAY", 3000),
        greatodeal_whatsapp="".join(ch for ch in _get("GREATODEAL_WHATSAPP", "923011060841") if ch.isdigit()),
        greatodeal_url=_get("GREATODEAL_URL", "https://greatodeal.tech"),
    )
