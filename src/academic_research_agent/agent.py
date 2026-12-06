"""ReAct orchestrator stub — full loop arrives in Phase 4."""

from __future__ import annotations

from academic_research_agent.config import Settings, get_settings


def run(question: str, settings: Settings | None = None) -> str:
    """Accept a research question and return a stub status message."""
    cfg = settings or get_settings()
    q = question.strip()
    if not q:
        return "error: empty research question"

    return (
        "Academic Research Agent PoC stub\n"
        f"question: {q}\n"
        f"sqlite_path: {cfg.sqlite_path}\n"
        f"max_steps: {cfg.max_steps}\n"
        "status: not implemented — pipeline starts in Phase 2+\n"
        "stack: OpenAlex + Crossref"
    )
