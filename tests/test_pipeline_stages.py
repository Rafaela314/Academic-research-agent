"""Screen / synthesize / draft stage tests."""

from academic_research_agent.models import (
    Publication,
    ResearchRun,
    ScreeningStatus,
    SourceApi,
)
from academic_research_agent.pipelines.draft import REQUIRED_SECTIONS, build_draft
from academic_research_agent.pipelines.screen import (
    classify_publication,
    screen_publications,
)
from academic_research_agent.pipelines.synthesize import synthesize_evidence
from academic_research_agent.store import SQLiteStore


def test_classify_relevant_and_needs_review() -> None:
    q = "artificial intelligence tutors schools"
    relevant_pub = Publication(
        title="Artificial intelligence tutors in schools",
        abstract="Study of tutors",
        source_api=SourceApi.OPENALEX,
    )
    weak_pub = Publication(
        title="Schools overview",
        source_api=SourceApi.OPENALEX,
    )
    status_r, _ = classify_publication(q, relevant_pub)
    status_w, _ = classify_publication(q, weak_pub)
    assert status_r == ScreeningStatus.RELEVANT
    assert status_w in {
        ScreeningStatus.NEEDS_REVIEW,
        ScreeningStatus.IRRELEVANT,
    }


def test_stages_persist_draft(tmp_path) -> None:
    db = tmp_path / "stages.sqlite"
    with SQLiteStore(db) as store:
        run = store.save_research_run(
            ResearchRun(research_question="AI tutors schools")
        )
        pub = store.save_publication(
            Publication(
                title="AI tutors schools study",
                abstract="AI tutors help schools learners practice.",
                authors=["A. Author"],
                doi="10.1000/demo",
                source_api=SourceApi.OPENALEX,
            )
        )
        screening = screen_publications(
            store=store,
            run_id=run.id,  # type: ignore[arg-type]
            question="AI tutors schools",
            publications=[pub],
        )
        claims, theme_map = synthesize_evidence(
            store=store,
            run_id=run.id,  # type: ignore[arg-type]
            question="AI tutors schools",
            publications=[pub],
            screening=screening,
        )
        draft = build_draft(
            store=store,
            run_id=run.id,  # type: ignore[arg-type]
            question="AI tutors schools",
            publications=[pub],
            claims=claims,
            theme_map=theme_map,
            stop_outcome="completed",
            output_dir=tmp_path / "out",
        )
        for _, heading in REQUIRED_SECTIONS:
            assert f"## {heading}" in draft.markdown
        assert draft.markdown_path is not None
