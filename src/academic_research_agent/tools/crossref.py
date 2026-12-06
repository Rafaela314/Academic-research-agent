"""Crossref verification adapter (PoC citation hygiene)."""

from __future__ import annotations

from typing import Any

import httpx

from academic_research_agent.models import VerificationEvent, VerificationStatus
from academic_research_agent.tools.http_client import build_client, get_json

CROSSREF_WORKS_URL = "https://api.crossref.org/works"


def verify_doi(
    doi: str,
    *,
    mailto: str,
    publication_id: str,
    client: httpx.Client | None = None,
) -> VerificationEvent:
    """Verify a DOI via Crossref. Never invent metadata on miss."""
    cleaned = doi.strip()
    if not cleaned:
        return VerificationEvent(
            publication_id=publication_id,
            provider="crossref",
            status=VerificationStatus.FAILED,
            detail="empty DOI",
        )

    owns_client = client is None
    http = client or build_client(mailto=mailto)
    try:
        url = f"{CROSSREF_WORKS_URL}/{cleaned}"
        data = get_json(http, url, params={"mailto": mailto})
        message: dict[str, Any] = data.get("message") or {}
        if not message.get("DOI") and not message.get("title"):
            return VerificationEvent(
                publication_id=publication_id,
                provider="crossref",
                status=VerificationStatus.UNVERIFIED,
                detail="Crossref response missing DOI/title",
            )
        return VerificationEvent(
            publication_id=publication_id,
            provider="crossref",
            status=VerificationStatus.VERIFIED,
            detail=f"verified:{message.get('DOI', cleaned)}",
        )
    except httpx.HTTPStatusError as exc:
        status = (
            VerificationStatus.UNVERIFIED
            if exc.response.status_code == 404
            else VerificationStatus.FAILED
        )
        return VerificationEvent(
            publication_id=publication_id,
            provider="crossref",
            status=status,
            detail=f"HTTP {exc.response.status_code}",
        )
    except httpx.HTTPError as exc:
        return VerificationEvent(
            publication_id=publication_id,
            provider="crossref",
            status=VerificationStatus.FAILED,
            detail=str(exc),
        )
    finally:
        if owns_client:
            http.close()
