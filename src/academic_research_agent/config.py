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

    llm_provider: str = "openai_compatible"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen3:8b"
    llm_temperature: float = 0.2
    llm_max_input_tokens: int = Field(default=4000, ge=1)
    llm_max_output_tokens: int = Field(default=1600, ge=1)
    llm_max_calls_per_run: int = Field(default=12, ge=0)
    llm_max_cost_usd: float = Field(default=0.0, ge=0.0)
    llm_max_retries: int = Field(default=2, ge=0)
    llm_timeout_seconds: float = Field(default=180.0, ge=30.0)
    llm_screen_batch_size: int = Field(default=8, ge=1, le=20)
    llm_max_publications: int = Field(default=20, ge=5, le=50)
    llm_enabled: bool = True

    judge_enabled: bool = True
    judge_model: str = "llama3.2:3b"
    judge_max_output_tokens: int = Field(default=250, ge=50)

    openalex_mailto: str = "you@example.com"
    crossref_mailto: str = "you@example.com"
    # ISO 639-1 codes, comma-separated (OpenAlex language filter).
    openalex_languages: str = "en,es"
    # Soft coverage goal: warn if a theme query returns fewer hits.
    min_pubs_per_theme: int = Field(default=2, ge=0)

    def openalex_language_list(self) -> list[str]:
        codes = [
            c.strip().lower()
            for c in self.openalex_languages.split(",")
            if c.strip()
        ]
        return codes or ["en", "es"]

    sqlite_path: str = "data/academic_research_agent.sqlite"
    iteration_log_path: str = "docs/iteration-log.md"

    max_steps: int = Field(default=20, ge=1)
    max_query_revisions: int = Field(default=3, ge=0)
    max_retries: int = Field(default=2, ge=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
