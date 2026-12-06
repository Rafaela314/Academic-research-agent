"""Screen / synthesize / draft stage tests (no keyword screening path)."""

from academic_research_agent.models import (
    Publication,
    ResearchRun,
    RunPublication,
    ScreeningStatus,
    SourceApi,
)
from academic_research_agent.pipelines.draft import REQUIRED_SECTIONS, build_draft
from academic_research_agent.pipelines.synthesize import synthesize_evidence
from academic_research_agent.store import SQLiteStore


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
        assert pub.id is not None and run.id is not None
        screening = [
            store.save_run_publication(
                RunPublication(
                    run_id=run.id,
                    publication_id=pub.id,
                    screening_status=ScreeningStatus.RELEVANT,
                    screening_reason="fixture",
                )
            )
        ]
        claims, theme_map = synthesize_evidence(
            store=store,
            run_id=run.id,
            question="AI tutors schools",
            publications=[pub],
            screening=screening,
        )
        draft = build_draft(
            store=store,
            run_id=run.id,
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
