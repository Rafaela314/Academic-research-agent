"""Literature screening: relevant | irrelevant | needs_review."""

from __future__ import annotations

from datetime import datetime, timezone

from academic_research_agent.models import (
    Publication,
    RunPublication,
    ScreeningStatus,
)
from academic_research_agent.store import SQLiteStore


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in text.split() if len(t) > 3}


def classify_publication(question: str, pub: Publication) -> tuple[ScreeningStatus, str]:
    """Heuristic screen for PoC (LLM screening can replace later)."""
    q_tokens = _tokens(question)
    blob = f"{pub.title} {pub.abstract or ''}"
    overlap = q_tokens & _tokens(blob)
    if len(overlap) >= 2:
        return ScreeningStatus.RELEVANT, f"title/abstract overlap: {sorted(overlap)[:5]}"
    if len(overlap) == 1:
        return ScreeningStatus.NEEDS_REVIEW, f"weak overlap: {sorted(overlap)}"
    return ScreeningStatus.IRRELEVANT, "no meaningful token overlap with question"


def screen_publications(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    publications: list[Publication],
) -> list[RunPublication]:
    results: list[RunPublication] = []
    now = datetime.now(timezone.utc)
    for pub in publications:
        if not pub.id:
            continue
        status, reason = classify_publication(question, pub)
        link = store.save_run_publication(
            RunPublication(
                run_id=run_id,
                publication_id=pub.id,
                screening_status=status,
                screening_reason=reason,
                theme_tags=[],
                reviewed_by_human=False,
                screened_at=now,
            )
        )
        results.append(link)
    return results
