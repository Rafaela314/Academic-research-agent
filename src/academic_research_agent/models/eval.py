"""Evaluation gold set and metric results."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from academic_research_agent.models.publication import utc_now


class EvalRun(BaseModel):
    id: str | None = None
    name: str
    notes: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class EvalGoldItem(BaseModel):
    id: str | None = None
    doi: str | None = None
    title: str
    abstract: str | None = None
    relevant: bool
    theme_tags: list[str] = Field(default_factory=list)


class EvalRunResult(BaseModel):
    id: str | None = None
    eval_run_id: str
    research_run_id: str | None = None
    metric_name: str
    metric_value: float
    details: dict | None = None
    created_at: datetime = Field(default_factory=utc_now)
