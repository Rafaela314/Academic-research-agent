"""Tests for LLM fallback audit logging."""

from academic_research_agent.models import ResearchRun
from academic_research_agent.pipelines.llm_fallback import log_llm_fallback
from academic_research_agent.store import SQLiteStore


def test_log_llm_fallback_persists_event(tmp_path) -> None:
    db = tmp_path / "t.sqlite"
    with SQLiteStore(str(db)) as store:
        run = store.save_research_run(ResearchRun(research_question="q"))
        assert run.id is not None
        log_llm_fallback(
            store,
            run_id=run.id,
            stage="screen",
            exc=ValueError("LLM response empty content"),
        )
        events = store.list_run_events(run.id)
        assert len(events) == 1
        assert events[0].step == "llm_fallback_screen"
        assert "empty content" in events[0].message
        assert events[0].payload is not None
        assert events[0].payload["fallback"] == "heuristic"
