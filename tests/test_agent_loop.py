"""Agent loop tests with fake OpenAlex/Crossref (no live network)."""

from academic_research_agent.agent import run
from academic_research_agent.config import Settings
from academic_research_agent.models import (
    Publication,
    SourceApi,
    VerificationEvent,
    VerificationStatus,
)
from academic_research_agent.store import SQLiteStore


def test_run_adapts_query_and_logs_stop_reason(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "agent.sqlite"
    calls: list[str] = []

    def fake_search(query, *, mailto, limit=10, client=None, languages=None):
        calls.append(query)
        if "review" in query:
            return [
                Publication(
                    title="AI tutors for learners review",
                    abstract="AI tutors help learners practice skills.",
                    doi="10.1000/hit",
                    authors=["A. Author"],
                    source_api=SourceApi.OPENALEX,
                )
            ]
        return []

    def fake_verify(doi, *, mailto, publication_id, client=None):
        return VerificationEvent(
            publication_id=publication_id,
            provider="crossref",
            status=VerificationStatus.VERIFIED,
            detail=f"verified:{doi}",
        )

    monkeypatch.setattr(
        "academic_research_agent.pipelines.retrieve.search_works", fake_search
    )
    monkeypatch.setattr(
        "academic_research_agent.pipelines.verify.verify_doi", fake_verify
    )

    settings = Settings(
        _env_file=None,
        sqlite_path=str(db_path),
        max_query_revisions=3,
        openalex_mailto="t@e.com",
        crossref_mailto="t@e.com",
        llm_enabled=False,
        iteration_log_path=str(tmp_path / "iteration-log.md"),
    )
    output = run("AI tutors learners", settings=settings)

    assert "stop_reason: draft_completed" in output
    assert "outcome: completed" in output
    assert "iteration_log:" in output
    assert len(calls) >= 2
    assert any("review" in c for c in calls)
    assert (tmp_path / "iteration-log.md").is_file()

    with SQLiteStore(db_path) as store:
        run_id = output.split("run_id: ")[1].split("\n")[0]
        events = store.list_run_events(run_id)
        assert any(e.step == "stop" for e in events)
        loaded = store.get_research_run(run_id)
        assert loaded is not None
        assert loaded.stop_reason == "draft_completed"
