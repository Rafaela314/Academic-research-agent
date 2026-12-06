"""Canonical publication metadata."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from academic_research_agent.models.enums import SourceApi


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Publication(BaseModel):
    id: str | None = None
    doi: str | None = None
    title: str
    abstract: str | None = None
    authors: list[str] = Field(default_factory=list)
    publication_year: int | None = None
    journal: str | None = None
    source_url: str | None = None
    source_api: SourceApi = SourceApi.OPENALEX
    source_ids: dict[str, str] = Field(default_factory=dict)
    metadata_verified: bool = False
    created_at: datetime = Field(default_factory=utc_now)
