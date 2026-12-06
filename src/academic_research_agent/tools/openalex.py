"""OpenAlex retrieval adapter (PoC literature source)."""

from __future__ import annotations

from typing import Any

import httpx

from academic_research_agent.models import Publication, SourceApi
from academic_research_agent.tools.http_client import build_client, get_json

OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def _doi_from_openalex(doi_field: str | None) -> str | None:
    if not doi_field:
        return None
    return doi_field.removeprefix("https://doi.org/").strip() or None


def _authors_from_work(work: dict[str, Any]) -> list[str]:
    authors: list[str] = []
    for authorship in work.get("authorships") or []:
        author = authorship.get("author") or {}
        name = author.get("display_name")
        if name:
            authors.append(name)
    return authors


def work_to_publication(work: dict[str, Any]) -> Publication | None:
    title = (work.get("display_name") or work.get("title") or "").strip()
    if not title:
        return None
    primary = work.get("primary_location") or {}
    source = primary.get("source") or {}
    return Publication(
        doi=_doi_from_openalex(work.get("doi")),
        title=title,
        abstract=None,  # OpenAlex inverted abstract handled later if needed
        authors=_authors_from_work(work),
        publication_year=work.get("publication_year"),
        journal=source.get("display_name"),
        source_url=primary.get("landing_page_url") or work.get("id"),
        source_api=SourceApi.OPENALEX,
        source_ids={"openalex": work.get("id", "")},
    )


def search_works(
    query: str,
    *,
    mailto: str,
    limit: int = 10,
    client: httpx.Client | None = None,
) -> list[Publication]:
    """Search OpenAlex works and map hits to Publication models."""
    q = query.strip()
    if not q:
        raise ValueError("OpenAlex query must not be empty")
    if limit < 1:
        raise ValueError("limit must be >= 1")

    owns_client = client is None
    http = client or build_client(mailto=mailto)
    try:
        data = get_json(
            http,
            OPENALEX_WORKS_URL,
            params={"search": q, "per_page": min(limit, 50), "mailto": mailto},
        )
        publications: list[Publication] = []
        for work in data.get("results") or []:
            pub = work_to_publication(work)
            if pub is not None:
                publications.append(pub)
            if len(publications) >= limit:
                break
        return publications
    finally:
        if owns_client:
            http.close()
