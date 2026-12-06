"""PICO-lite + PRISMA counts tests."""

from academic_research_agent.models import (
    RunPublication,
    ScreeningStatus,
    VerificationEvent,
    VerificationStatus,
)
from academic_research_agent.pipelines.clarify import clarify_question
from academic_research_agent.pipelines.prisma_counts import (
    compute_prisma_counts,
    format_counts_markdown,
)


def test_clarify_extracts_pico_hints() -> None:
    run = clarify_question("AI tutors for K-12 learners and learning outcomes")
    assert run.pico.population
    assert run.pico.intervention
    assert "learning" in run.pico.outcomes or "outcome" in run.pico.outcomes


def test_prisma_counts_and_markdown() -> None:
    screening = [
        RunPublication(
            run_id="r",
            publication_id="p1",
            screening_status=ScreeningStatus.RELEVANT,
        ),
        RunPublication(
            run_id="r",
            publication_id="p2",
            screening_status=ScreeningStatus.IRRELEVANT,
        ),
    ]
    verifications = [
        VerificationEvent(
            publication_id="p1",
            status=VerificationStatus.VERIFIED,
        )
    ]
    counts = compute_prisma_counts(
        identified=2,
        after_dedupe=2,
        screening=screening,
        claims_count=1,
        verifications=verifications,
    )
    assert counts["relevant"] == 1
    assert counts["crossref_verified"] == 1
    md = format_counts_markdown(counts)
    assert "Identified (OpenAlex)" in md
