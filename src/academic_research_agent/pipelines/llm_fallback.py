"""Log LLM stage failures (fail-hard audit trail)."""

from __future__ import annotations

from academic_research_agent.models import RunEvent
from academic_research_agent.store import SQLiteStore


def log_llm_failure(
    store: SQLiteStore,
    *,
    run_id: str,
    stage: str,
    exc: BaseException,
) -> None:
    """Print and persist why an LLM stage failed (no heuristic when LLM enabled)."""
    reason = f"{type(exc).__name__}: {exc}"
    print(f"[run {run_id[:8]}] {stage} FAILED ({reason})", flush=True)
    store.save_run_event(
        RunEvent(
            run_id=run_id,
            step=f"llm_failure_{stage}",
            tool_name="llm",
            message=reason,
            payload={
                "stage": stage,
                "error_type": type(exc).__name__,
                "error": str(exc)[:500],
                "fail_hard": True,
            },
        )
    )


# Back-compat alias used by older tests / docs wording
def log_llm_fallback(
    store: SQLiteStore,
    *,
    run_id: str,
    stage: str,
    exc: BaseException,
) -> None:
    log_llm_failure(store, run_id=run_id, stage=stage, exc=exc)
