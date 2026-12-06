"""OpenAlex retrieval adapter (PoC literature source)."""

from __future__ import annotations

from typing import Any

import httpx

from academic_research_agent.models import Publication, SourceApi
from academic_research_agent.tools.http_client import build_client, get_json

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
DEFAULT_LANGUAGES = ("en", "es")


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


def language_filter_param(languages: list[str] | tuple[str, ...]) -> str:
    """Build OpenAlex OR filter for allowed languages."""
    codes = [c.strip().lower() for c in languages if c.strip()]
    if not codes:
        codes = list(DEFAULT_LANGUAGES)
    return "language:" + "|".join(codes)


def work_to_publication(work: dict[str, Any]) -> Publication | None:
    title = (work.get("display_name") or work.get("title") or "").strip()
    if not title:
        return None
    primary = work.get("primary_location") or {}
    source = primary.get("source") or {}
    lang = (work.get("language") or "").strip().lower() or None
    source_ids = {"openalex": work.get("id", "")}
    if lang:
        source_ids["language"] = lang
    return Publication(
        doi=_doi_from_openalex(work.get("doi")),
        title=title,
        abstract=None,  # OpenAlex inverted abstract handled later if needed
        authors=_authors_from_work(work),
        publication_year=work.get("publication_year"),
        journal=source.get("display_name"),
        source_url=primary.get("landing_page_url") or work.get("id"),
        source_api=SourceApi.OPENALEX,
        source_ids=source_ids,
    )


def search_works(
    query: str,
    *,
    mailto: str,
    limit: int = 10,
    languages: list[str] | tuple[str, ...] | None = None,
    client: httpx.Client | None = None,
) -> list[Publication]:
    """Search OpenAlex works; restrict to allowlisted languages (default en|es)."""
    q = query.strip()
    if not q:
        raise ValueError("OpenAlex query must not be empty")
    if limit < 1:
        raise ValueError("limit must be >= 1")

    allowed = [c.strip().lower() for c in (languages or DEFAULT_LANGUAGES) if c.strip()]
    if not allowed:
        allowed = list(DEFAULT_LANGUAGES)

    owns_client = client is None
    http = client or build_client(mailto=mailto)
    try:
        data = get_json(
            http,
            OPENALEX_WORKS_URL,
            params={
                "search": q,
                "per_page": min(limit, 50),
                "mailto": mailto,
                "filter": language_filter_param(allowed),
            },
        )
        publications: list[Publication] = []
        for work in data.get("results") or []:
            lang = (work.get("language") or "").strip().lower()
            # Drop only when language is known and outside allowlist.
            if lang and lang not in allowed:
                continue
            pub = work_to_publication(work)
            if pub is not None:
                publications.append(pub)
            if len(publications) >= limit:
                break
        return publications
    finally:
        if owns_client:
            http.close()
