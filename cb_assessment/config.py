from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    break_tool: str
    max_steps: int


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql://postgres:postgres@localhost:55432/cb_assessment",
        ),
        break_tool=os.getenv("BREAK_TOOL", "").strip().lower(),
        max_steps=int(os.getenv("MAX_STEPS", "6")),
    )
