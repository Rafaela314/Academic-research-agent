"""Agent loop tests with fake OpenAlex/Crossref/LLM (no live network)."""

from academic_research_agent.agent import run
from academic_research_agent.config import Settings
from academic_research_agent.models import (
    Claim,
    Draft,
    Publication,
    RunPublication,
    ScreeningStatus,
    SourceApi,
    ThemeMap,
    VerificationEvent,
    VerificationStatus,
)
from academic_research_agent.pipelines.query_plan_llm import ThemeQuery
from academic_research_agent.store import SQLiteStore


def test_llm_disabled_is_rejected(tmp_path) -> None:
    settings = Settings(
        _env_file=None,
        sqlite_path=str(tmp_path / "x.sqlite"),
        llm_enabled=False,
        iteration_log_path=str(tmp_path / "iteration-log.md"),
    )
    out = run("AI tutors learners", settings=settings)
    assert out.startswith("error: LLM_ENABLED=false")


def test_run_adapts_query_and_logs_stop_reason(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "agent.sqlite"
    calls: list[str] = []

    def fake_search(query, *, mailto, limit=10, client=None, languages=None):
        calls.append(query)
        return [
            Publication(
                title="AI tutors for learners review",
                abstract="AI tutors help learners practice skills.",
                doi="10.1000/hit",
                authors=["A. Author"],
                source_api=SourceApi.OPENALEX,
            )
        ]

    def fake_verify(doi, *, mailto, publication_id, client=None):
        return VerificationEvent(
            publication_id=publication_id,
            provider="crossref",
            status=VerificationStatus.VERIFIED,
            detail=f"verified:{doi}",
        )

    def fake_plan(**kwargs):
        return [
            ThemeQuery(
                name="Intervention",
                query="AI tutors learners review",
                rationale="test",
            )
        ]

    def fake_screen(**kwargs):
        pubs = kwargs["publications"]
        store = kwargs["store"]
        run_id = kwargs["run_id"]
        out = []
        for pub in pubs:
            assert pub.id
            out.append(
                store.save_run_publication(
                    RunPublication(
                        run_id=run_id,
                        publication_id=pub.id,
                        screening_status=ScreeningStatus.RELEVANT,
                        screening_reason="test",
                    )
                )
            )
        return out

    def fake_synth(**kwargs):
        store = kwargs["store"]
        run_id = kwargs["run_id"]
        pubs = kwargs["publications"]
        claims = []
        for pub in pubs:
            claims.append(
                store.save_claim(
                    Claim(
                        run_id=run_id,
                        publication_id=pub.id,
                        statement="Tutors help learners.",
                        theme_tags=["Intervention"],
                    )
                )
            )
        theme_map = store.save_theme_map(
            ThemeMap(
                run_id=run_id,
                themes=[{"name": "Intervention", "summary": "test"}],
                tensions=[],
                gaps=["Need more trials"],
                insufficient_evidence=[],
            )
        )
        return claims, theme_map

    def fake_draft(**kwargs):
        store = kwargs["store"]
        run_id = kwargs["run_id"]
        path = tmp_path / "draft.md"
        path.write_text("# Draft\n", encoding="utf-8")
        return store.save_draft(
            Draft(
                run_id=run_id,
                title="Draft",
                markdown="# Draft\n",
                markdown_path=str(path),
                sections={},
            )
        )

    monkeypatch.setattr(
        "academic_research_agent.pipelines.retrieve.search_works", fake_search
    )
    monkeypatch.setattr(
        "academic_research_agent.pipelines.verify.verify_doi", fake_verify
    )
    monkeypatch.setattr(
        "academic_research_agent.agent.build_query_plan_llm", fake_plan
    )
    monkeypatch.setattr(
        "academic_research_agent.agent.screen_publications_llm", fake_screen
    )
    monkeypatch.setattr(
        "academic_research_agent.agent.synthesize_evidence_llm", fake_synth
    )
    monkeypatch.setattr(
        "academic_research_agent.agent.build_draft_llm", fake_draft
    )

    settings = Settings(
        _env_file=None,
        sqlite_path=str(db_path),
        max_query_revisions=3,
        openalex_mailto="t@e.com",
        crossref_mailto="t@e.com",
        llm_enabled=True,
        llm_max_calls_per_run=12,
        iteration_log_path=str(tmp_path / "iteration-log.md"),
    )
    output = run("AI tutors learners", settings=settings)

    assert "stop_reason: draft_completed" in output
    assert "outcome: completed" in output
    assert "iteration_log:" in output
    assert "stack: OpenAlex + Crossref +" in output
    assert len(calls) >= 1
    assert (tmp_path / "iteration-log.md").is_file()

    with SQLiteStore(db_path) as store:
        run_id = output.split("run_id: ")[1].split("\n")[0]
        events = store.list_run_events(run_id)
        assert any(e.step == "stop" for e in events)
        loaded = store.get_research_run(run_id)
        assert loaded is not None
        assert loaded.stop_reason == "draft_completed"
