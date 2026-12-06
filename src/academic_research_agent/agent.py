"""ReAct-style orchestrator for the PoC pipeline."""

from __future__ import annotations

from pathlib import Path

from academic_research_agent.config import Settings, get_settings
from academic_research_agent.models import ResearchRun, RunEvent, RunStatus
from academic_research_agent.pipelines.retrieve import retrieve_with_adaptation
from academic_research_agent.pipelines.verify import verify_publications
from academic_research_agent.store import SQLiteStore

PROMPT_PATH = Path(__file__).parent / "prompts" / "system_react.txt"
DEFAULT_MIN_RESULTS = 1


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def run(question: str, settings: Settings | None = None) -> str:
    """Run retrieve → adapt query → verify; persist stop_reason."""
    cfg = settings or get_settings()
    q = question.strip()
    if not q:
        return "error: empty research question"

    _ = load_system_prompt()  # fixed prompt loaded every run
    store = SQLiteStore(cfg.sqlite_path)
    try:
        research_run = store.save_research_run(
            ResearchRun(
                research_question=q,
                clarified_question=q,
                status=RunStatus.RUNNING,
                max_steps=cfg.max_steps,
                model_name=cfg.llm_model or None,
            )
        )
        assert research_run.id is not None

        retrieval = retrieve_with_adaptation(
            store=store,
            run_id=research_run.id,
            question=q,
            mailto=cfg.openalex_mailto,
            max_query_revisions=cfg.max_query_revisions,
            min_results=DEFAULT_MIN_RESULTS,
        )

        verifications = verify_publications(
            store=store,
            publications=retrieval.publications,
            mailto=cfg.crossref_mailto,
        )

        if retrieval.publications:
            stop_reason = "retrieved_and_verified"
            status = RunStatus.COMPLETED
        elif retrieval.revisions_used >= cfg.max_query_revisions:
            stop_reason = "max_query_revisions"
            status = RunStatus.FAILED
        else:
            stop_reason = "no_results"
            status = RunStatus.FAILED

        research_run.status = status
        research_run.stop_reason = stop_reason
        store.save_research_run(research_run)
        store.save_run_event(
            RunEvent(
                run_id=research_run.id,
                step="stop",
                message=f"stop_reason={stop_reason}",
                payload={
                    "publications": len(retrieval.publications),
                    "revisions": retrieval.revisions_used,
                    "verifications": len(verifications),
                },
            )
        )

        return (
            f"run_id: {research_run.id}\n"
            f"status: {status.value}\n"
            f"stop_reason: {stop_reason}\n"
            f"publications: {len(retrieval.publications)}\n"
            f"query_revisions: {retrieval.revisions_used}\n"
            f"verifications: {len(verifications)}\n"
            f"stack: OpenAlex + Crossref"
        )
    finally:
        store.close()
