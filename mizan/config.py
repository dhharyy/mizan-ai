"""Runtime configuration, loaded from environment variables (.env).

Only one secret is needed: GEMINI_API_KEY. It is read from the environment and never logged
or sent to the browser.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# override=True: the project .env wins over stale user-level variables (e.g. an old GEMINI_API_KEY).
load_dotenv(PROJECT_ROOT / ".env", override=True)


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None
    gemini_model: str
    data_file: str
    fx_base_url: str
    currency: str
    timezone: str
    demo_mode: bool = False  # True = scripted AI (no Gemini key needed); see mizan/demo_llm.py

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def now(self) -> datetime:
        return datetime.now(self.tz)

    def data_path(self) -> Path:
        p = Path(self.data_file)
        return p if p.is_absolute() else PROJECT_ROOT / p

    def missing(self) -> list[str]:
        """Names of required settings that are not configured (values are never exposed)."""
        if not self.gemini_api_key or self.gemini_api_key.startswith("your_"):
            return ["GEMINI_API_KEY"]
        return []


def load_settings() -> Settings:
    from .fx import DEFAULT_BASE_URL
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        data_file=os.getenv("MIZAN_DATA_FILE", "data/ledger.json"),
        fx_base_url=os.getenv("MIZAN_FX_URL", DEFAULT_BASE_URL),
        currency=os.getenv("MIZAN_CURRENCY", "SAR"),
        timezone=os.getenv("MIZAN_TIMEZONE", "Asia/Riyadh"),
        # Demo Mode is used automatically when no Gemini key is set, or when MIZAN_DEMO_MODE=1.
        # (A real Gemini key is ~39 characters; anything shorter is a placeholder or stale value.)
        demo_mode=os.getenv("MIZAN_DEMO_MODE", "").lower() in ("1", "true", "yes")
        or len((os.getenv("GEMINI_API_KEY") or "").strip()) < 30 or (os.getenv("GEMINI_API_KEY") or "").startswith("your_"),
    )
