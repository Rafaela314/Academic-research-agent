"""OpenAlex retrieval with visible query adaptation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from academic_research_agent.models import (
    Publication,
    RunEvent,
    SearchQuery,
    SourceApi,
)
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.openalex import search_works

SearchFn = Callable[..., list[Publication]]


@dataclass
class RetrievalResult:
    publications: list[Publication] = field(default_factory=list)
    revisions_used: int = 0
    final_query: str = ""


def revise_query(question: str, attempt: int) -> str:
    """Deterministic query revision when results are poor."""
    base = question.strip()
    if attempt <= 0:
        return base
    if attempt == 1:
        return f"{base} review"
    return f"{base} literature review"


def retrieve_with_adaptation(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    mailto: str,
    max_query_revisions: int,
    min_results: int = 1,
    limit: int = 10,
    search_fn: SearchFn | None = None,
) -> RetrievalResult:
    search = search_fn or search_works
    attempts = max_query_revisions + 1
    previous_query_id: str | None = None
    result = RetrievalResult()

    for attempt in range(attempts):
        query_text = revise_query(question, attempt)
        pubs = search(query_text, mailto=mailto, limit=limit)
        saved_query = store.save_search_query(
            SearchQuery(
                run_id=run_id,
                query_text=query_text,
                source_api=SourceApi.OPENALEX,
                revision_of=previous_query_id,
                results_count=len(pubs),
            )
        )
        previous_query_id = saved_query.id
        result.final_query = query_text
        result.revisions_used = attempt
        result.publications = pubs

        store.save_run_event(
            RunEvent(
                run_id=run_id,
                step="retrieve",
                tool_name="openalex",
                message=f"query attempt {attempt}: {len(pubs)} hits",
                payload={"query": query_text, "results_count": len(pubs)},
            )
        )

        if len(pubs) >= min_results:
            for pub in pubs:
                saved = store.save_publication(pub)
                # keep ids on in-memory objects for verify step
                pub.id = saved.id
            return result

    return result
