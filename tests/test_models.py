"""Smoke tests for Pydantic models."""

from academic_research_agent.models import (
    Publication,
    ResearchRun,
    RunStatus,
    ScreeningStatus,
    SourceApi,
)


def test_publication_required_fields() -> None:
    pub = Publication(
        title="Example paper",
        authors=["Ada Lovelace"],
        abstract="An abstract",
        journal="Example Journal",
        source_url="https://example.org/paper",
        source_api=SourceApi.OPENALEX,
    )
    assert pub.title == "Example paper"
    assert pub.metadata_verified is False
    assert pub.created_at is not None


def test_research_run_defaults() -> None:
    run = ResearchRun(research_question="How does X relate to Y?")
    assert run.status == RunStatus.PENDING
    assert run.stop_reason is None
    assert run.themes == []


def test_screening_status_values() -> None:
    assert ScreeningStatus.RELEVANT.value == "relevant"
    assert ScreeningStatus.IRRELEVANT.value == "irrelevant"
    assert ScreeningStatus.NEEDS_REVIEW.value == "needs_review"
    assert ScreeningStatus.INCLUDE.value == "relevant"  # alias
    assert ScreeningStatus.EXCLUDE.value == "irrelevant"  # alias
