"""Environment-backed settings for the PoC agent."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_api_key: str = ""
    llm_model: str = ""

    openalex_mailto: str = "you@example.com"
    crossref_mailto: str = "you@example.com"

    sqlite_path: str = "data/academic_research_agent.sqlite"

    max_steps: int = Field(default=20, ge=1)
    max_query_revisions: int = Field(default=3, ge=0)
    max_retries: int = Field(default=2, ge=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
