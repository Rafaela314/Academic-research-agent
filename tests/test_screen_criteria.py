"""Unit tests for 5-criteria screening rule."""

from academic_research_agent.models import ScreeningStatus
from academic_research_agent.pipelines.screen_llm import status_from_criteria


def test_all_yes_is_relevant() -> None:
    c = {
        "population": "Yes",
        "intervention": "Yes",
        "outcomes": "Yes",
        "evidence_type": "Yes",
        "link": "Yes",
    }
    assert status_from_criteria(c) == ScreeningStatus.RELEVANT


def test_any_no_is_irrelevant() -> None:
    c = {
        "population": "Yes",
        "intervention": "No",
        "outcomes": "Yes",
        "evidence_type": "Yes",
        "link": "Yes",
    }
    assert status_from_criteria(c) == ScreeningStatus.IRRELEVANT


def test_unclear_without_no_is_needs_review() -> None:
    c = {
        "population": "Yes",
        "intervention": "Yes",
        "outcomes": "Unclear",
        "evidence_type": "Yes",
        "link": "Yes",
    }
    assert status_from_criteria(c) == ScreeningStatus.NEEDS_REVIEW


def test_incomplete_criteria_returns_none() -> None:
    assert status_from_criteria({"population": "Yes"}) is None
