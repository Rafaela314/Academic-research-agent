"""Research run, queries, screening links, and events."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from academic_research_agent.models.enums import (
    RunStatus,
    ScreeningStatus,
    SourceApi,
)
from academic_research_agent.models.publication import utc_now


class PicoLite(BaseModel):
    """Lightweight PICO framing (not a full systematic-review protocol)."""

    population: str | None = None
    intervention: str | None = None
    comparator: str | None = None
    outcomes: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)


class ResearchRun(BaseModel):
    id: str | None = None
    research_question: str
    clarified_question: str | None = None
    themes: list[str] = Field(default_factory=list)
    time_window_start: int | None = None
    time_window_end: int | None = None
    exclusions: list[str] = Field(default_factory=list)
    pico: PicoLite = Field(default_factory=PicoLite)
    status: RunStatus = RunStatus.PENDING
    stop_reason: str | None = None
    model_name: str | None = None
    max_steps: int = 20
    created_at: datetime = Field(default_factory=utc_now)


class SearchQuery(BaseModel):
    id: str | None = None
    run_id: str
    query_text: str
    source_api: SourceApi = SourceApi.OPENALEX
    revision_of: str | None = None
    results_count: int = 0
    created_at: datetime = Field(default_factory=utc_now)


class RunPublication(BaseModel):
    id: str | None = None
    run_id: str
    publication_id: str
    screening_status: ScreeningStatus = ScreeningStatus.PENDING
    screening_reason: str = ""
    theme_tags: list[str] = Field(default_factory=list)
    reviewed_by_human: bool = False
    screened_at: datetime | None = None


class RunEvent(BaseModel):
    id: str | None = None
    run_id: str
    step: str
    tool_name: str | None = None
    message: str
    payload: dict | None = None
    created_at: datetime = Field(default_factory=utc_now)
