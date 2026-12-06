"""Round-trip tests for SQLite store (fake run + eval metrics)."""

from pathlib import Path

from academic_research_agent.models import (
    Claim,
    Draft,
    EvalGoldItem,
    EvalRun,
    EvalRunResult,
    Publication,
    ResearchRun,
    RunEvent,
    RunPublication,
    RunStatus,
    ScreeningStatus,
    SearchQuery,
    SourceApi,
    ThemeMap,
    VerificationEvent,
    VerificationStatus,
)
from academic_research_agent.store import SQLiteStore


def test_full_cycle_round_trip(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    with SQLiteStore(db_path) as store:
        run = store.save_research_run(
            ResearchRun(
                research_question="AI tutors in education",
                clarified_question="How are AI tutors used in K-12?",
                themes=["AI tutors", "K-12"],
                status=RunStatus.RUNNING,
            )
        )
        assert run.id is not None

        q1 = store.save_search_query(
            SearchQuery(
                run_id=run.id,
                query_text="AI tutor K-12",
                source_api=SourceApi.OPENALEX,
                results_count=0,
            )
        )
        store.save_search_query(
            SearchQuery(
                run_id=run.id,
                query_text="artificial intelligence tutoring schools",
                source_api=SourceApi.OPENALEX,
                revision_of=q1.id,
                results_count=1,
            )
        )

        pub = store.save_publication(
            Publication(
                doi="10.1000/example",
                title="AI tutors in schools",
                abstract="A study of AI tutors.",
                authors=["A. Author"],
                publication_year=2024,
                journal="Education Review",
                source_url="https://example.org/ai-tutors",
                source_api=SourceApi.OPENALEX,
                source_ids={"openalex": "W123"},
            )
        )
        store.save_run_publication(
            RunPublication(
                run_id=run.id,
                publication_id=pub.id,  # type: ignore[arg-type]
                screening_status=ScreeningStatus.RELEVANT,
                screening_reason="On-topic for AI tutors",
                theme_tags=["AI tutors"],
            )
        )
        store.save_claim(
            Claim(
                run_id=run.id,
                publication_id=pub.id,
                statement="AI tutors can support personalized practice.",
                theme_tags=["AI tutors"],
                is_inference=False,
            )
        )
        store.save_theme_map(
            ThemeMap(
                run_id=run.id,
                themes=[{"name": "AI tutors", "summary": "Personalization"}],
                tensions=[],
                gaps=["Long-term outcomes unclear"],
                insufficient_evidence=[],
            )
        )
        store.save_draft(
            Draft(
                run_id=run.id,
                title="AI Tutors in K-12: A Narrative Review",
                markdown="# Draft\n\nPlaceholder.",
                sections={"introduction": "Intro text"},
            )
        )
        store.save_verification_event(
            VerificationEvent(
                publication_id=pub.id,  # type: ignore[arg-type]
                status=VerificationStatus.VERIFIED,
                detail="Matched Crossref DOI",
            )
        )
        store.save_run_event(
            RunEvent(
                run_id=run.id,
                step="retrieve",
                tool_name="openalex",
                message="Revised query after zero hits",
                payload={"revision_of": q1.id},
            )
        )

        run.status = RunStatus.COMPLETED
        run.stop_reason = "enough_included_papers"
        store.save_research_run(run)

        loaded = store.get_research_run(run.id)
        assert loaded is not None
        assert loaded.stop_reason == "enough_included_papers"
        assert loaded.themes == ["AI tutors", "K-12"]

        loaded_pub = store.get_publication(pub.id)  # type: ignore[arg-type]
        assert loaded_pub is not None
        assert loaded_pub.abstract == "A study of AI tutors."
        assert loaded_pub.journal == "Education Review"
        assert loaded_pub.source_url == "https://example.org/ai-tutors"

        events = store.list_run_events(run.id)
        assert len(events) == 1
        assert events[0].tool_name == "openalex"


def test_eval_metrics_round_trip(tmp_path: Path) -> None:
    db_path = tmp_path / "eval.sqlite"
    with SQLiteStore(db_path) as store:
        run = store.save_research_run(
            ResearchRun(research_question="eval harness question")
        )
        eval_run = store.save_eval_run(
            EvalRun(name="smoke-metrics", notes="PoC labelled set")
        )
        store.save_eval_gold_item(
            EvalGoldItem(
                title="Gold paper",
                abstract="Relevant abstract",
                relevant=True,
                theme_tags=["tutors"],
            )
        )
        store.save_eval_run_result(
            EvalRunResult(
                eval_run_id=eval_run.id,  # type: ignore[arg-type]
                research_run_id=run.id,
                metric_name="recall",
                metric_value=0.75,
                details={"tp": 3, "fn": 1},
            )
        )
        store.save_eval_run_result(
            EvalRunResult(
                eval_run_id=eval_run.id,  # type: ignore[arg-type]
                research_run_id=run.id,
                metric_name="precision",
                metric_value=0.6,
                details={"tp": 3, "fp": 2},
            )
        )

        metrics = store.list_eval_metrics(eval_run.id)  # type: ignore[arg-type]
        names = {m.metric_name: m.metric_value for m in metrics}
        assert names["recall"] == 0.75
        assert names["precision"] == 0.6
