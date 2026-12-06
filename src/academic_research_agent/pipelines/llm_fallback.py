"""Log LLM stage failures when falling back to heuristics."""

from __future__ import annotations

from academic_research_agent.models import RunEvent
from academic_research_agent.store import SQLiteStore


def log_llm_fallback(
    store: SQLiteStore,
    *,
    run_id: str,
    stage: str,
    exc: BaseException,
) -> None:
    """Print and persist why an LLM stage used heuristic fallback."""
    reason = f"{type(exc).__name__}: {exc}"
    print(f"[run {run_id[:8]}] {stage} FALLBACK → heuristic ({reason})", flush=True)
    store.save_run_event(
        RunEvent(
            run_id=run_id,
            step=f"llm_fallback_{stage}",
            tool_name="llm",
            message=reason,
            payload={
                "stage": stage,
                "error_type": type(exc).__name__,
                "error": str(exc)[:500],
                "fallback": "heuristic",
            },
        )
    )
