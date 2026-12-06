"""Claims, theme maps, drafts, and verification events."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from academic_research_agent.models.enums import VerificationStatus
from academic_research_agent.models.publication import utc_now


class Claim(BaseModel):
    id: str | None = None
    run_id: str
    publication_id: str | None = None
    statement: str
    theme_tags: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    is_inference: bool = False


class ThemeMap(BaseModel):
    id: str | None = None
    run_id: str
    themes: list[dict] = Field(default_factory=list)
    tensions: list[dict] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    insufficient_evidence: list[str] = Field(default_factory=list)


class Draft(BaseModel):
    id: str | None = None
    run_id: str
    title: str
    markdown_path: str | None = None
    markdown: str = ""
    sections: dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class VerificationEvent(BaseModel):
    id: str | None = None
    publication_id: str
    provider: str = "crossref"
    status: VerificationStatus
    detail: str | None = None
    checked_at: datetime = Field(default_factory=utc_now)
