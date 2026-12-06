"""OpenAlex retrieval with visible query adaptation and multi-theme merge."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from academic_research_agent.models import (
    Publication,
    RunEvent,
    SearchQuery,
    SourceApi,
)
from academic_research_agent.pipelines.query_plan_llm import ThemeQuery
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.openalex import search_works

SearchFn = Callable[..., list[Publication]]


@dataclass
class RetrievalResult:
    publications: list[Publication] = field(default_factory=list)
    revisions_used: int = 0
    final_query: str = ""
    theme_queries: list[dict] = field(default_factory=list)


def revise_query(question: str, attempt: int) -> str:
    """Deterministic query revision when results are poor."""
    base = question.strip()
    if attempt <= 0:
        return base
    if attempt == 1:
        return f"{base} review"
    return f"{base} literature review"


def _norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.lower().strip())


def _theme_set(pub: Publication) -> set[str]:
    raw = (pub.source_ids or {}).get("themes") or ""
    return {t.strip() for t in raw.split(",") if t.strip()}


def _merge_themes(into: Publication, other: Publication) -> None:
    themes = sorted(_theme_set(into) | _theme_set(other))
    ids = dict(into.source_ids or {})
    if themes:
        ids["themes"] = ",".join(themes)
    into.source_ids = ids


def dedupe_publications(pubs: list[Publication]) -> list[Publication]:
    """Dedupe by DOI first, else normalized title + year (merge theme tags)."""
    seen_doi: dict[str, Publication] = {}
    seen_title_year: dict[tuple[str, int | None], Publication] = {}
    out: list[Publication] = []
    for pub in pubs:
        doi = (pub.doi or "").strip().lower()
        if doi:
            if doi in seen_doi:
                _merge_themes(seen_doi[doi], pub)
                continue
            seen_doi[doi] = pub
            out.append(pub)
            continue
        key = (_norm_title(pub.title), pub.publication_year)
        if key in seen_title_year:
            _merge_themes(seen_title_year[key], pub)
            continue
        seen_title_year[key] = pub
        out.append(pub)
    return out


def retrieve_with_adaptation(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    mailto: str,
    max_query_revisions: int,
    min_results: int = 1,
    limit: int = 10,
    languages: list[str] | None = None,
    search_fn: SearchFn | None = None,
) -> RetrievalResult:
    search = search_fn or search_works
    attempts = max_query_revisions + 1
    previous_query_id: str | None = None
    result = RetrievalResult()
    lang = languages or ["en", "es"]

    for attempt in range(attempts):
        query_text = revise_query(question, attempt)
        pubs = search(query_text, mailto=mailto, limit=limit, languages=lang)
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
                payload={
                    "query": query_text,
                    "results_count": len(pubs),
                    "languages": lang,
                },
            )
        )

        if len(pubs) >= min_results:
            for pub in pubs:
                saved = store.save_publication(pub)
                pub.id = saved.id
            return result

    return result


def retrieve_multi_theme(
    *,
    store: SQLiteStore,
    run_id: str,
    themes: list[ThemeQuery],
    mailto: str,
    per_theme_limit: int = 8,
    languages: list[str] | None = None,
    search_fn: SearchFn | None = None,
) -> RetrievalResult:
    """Run one OpenAlex search per theme; revise empty themes once; merge+dedupe."""
    search = search_fn or search_works
    result = RetrievalResult()
    merged: list[Publication] = []
    revisions = 0
    lang = languages or ["en", "es"]

    for theme in themes:
        query_text = theme.query
        pubs = search(
            query_text, mailto=mailto, limit=per_theme_limit, languages=lang
        )
        saved = store.save_search_query(
            SearchQuery(
                run_id=run_id,
                query_text=query_text,
                source_api=SourceApi.OPENALEX,
                results_count=len(pubs),
            )
        )
        if len(pubs) == 0:
            revised = revise_query(query_text, 1)
            pubs = search(
                revised, mailto=mailto, limit=per_theme_limit, languages=lang
            )
            revisions += 1
            store.save_search_query(
                SearchQuery(
                    run_id=run_id,
                    query_text=revised,
                    source_api=SourceApi.OPENALEX,
                    revision_of=saved.id,
                    results_count=len(pubs),
                )
            )
            query_text = revised

        store.save_run_event(
            RunEvent(
                run_id=run_id,
                step="retrieve",
                tool_name="openalex",
                message=f"theme={theme.name}: {len(pubs)} hits",
                payload={
                    "theme": theme.name,
                    "query": query_text,
                    "rationale": theme.rationale,
                    "results_count": len(pubs),
                    "languages": lang,
                },
            )
        )
        result.theme_queries.append(
            {
                "name": theme.name,
                "query": query_text,
                "results_count": len(pubs),
            }
        )
        for pub in pubs:
            ids = dict(pub.source_ids or {})
            existing = {
                t.strip()
                for t in (ids.get("themes") or "").split(",")
                if t.strip()
            }
            existing.add(theme.name)
            ids["themes"] = ",".join(sorted(existing))
            pub.source_ids = ids
        merged.extend(pubs)

    unique = dedupe_publications(merged)
    result.publications = unique
    result.revisions_used = revisions
    result.final_query = "; ".join(t.query for t in themes)

    for pub in unique:
        saved_pub = store.save_publication(pub)
        pub.id = saved_pub.id

    store.save_run_event(
        RunEvent(
            run_id=run_id,
            step="retrieve_merge",
            tool_name="openalex",
            message=f"merged={len(merged)} deduped={len(unique)}",
            payload={
                "merged_count": len(merged),
                "deduped_count": len(unique),
                "themes": result.theme_queries,
            },
        )
    )
    return result
