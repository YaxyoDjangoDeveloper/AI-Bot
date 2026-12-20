from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    BOT_TOKEN: str = ""
    ADMIN_IDS: Annotated[list[int], NoDecode] = []
    PAYMENT_GROUP_ID: int = 0
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    DATABASE_URL: str = f"sqlite+aiosqlite:///data/superbot.db"
    CARD_NUMBER: str = "8600 0000 0000 0000"
    CARD_OWNER: str = "Ism Familiya"
    DOWNLOAD_DIR: Path = Path("./downloads")
    MAX_FILE_MB: int = 50
    COOKIES_FILE: str = ""

    @field_validator("ADMIN_IDS", mode="before")
    @classmethod
    def parse_admin_ids(cls, value: object) -> list[int]:
        if value is None or value == "":
            return []
        if isinstance(value, int):
            return [value]
        if isinstance(value, list):
            return [int(v) for v in value if str(v).strip()]
        if isinstance(value, str):
            return [
                int(item.strip())
                for item in value.split(",")
                if item.strip().lstrip("-").isdigit()
            ]
        raise ValueError("ADMIN_IDS must be a comma-separated list of integers")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
