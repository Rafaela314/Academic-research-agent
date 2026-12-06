"""Crossref verification pass over retrieved publications."""

from __future__ import annotations

from typing import Callable

from academic_research_agent.models import (
    Publication,
    VerificationEvent,
    VerificationStatus,
)
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.crossref import verify_doi

VerifyFn = Callable[..., VerificationEvent]


def verify_publications(
    *,
    store: SQLiteStore,
    publications: list[Publication],
    mailto: str,
    verify_fn: VerifyFn | None = None,
) -> list[VerificationEvent]:
    verify = verify_fn or verify_doi
    events: list[VerificationEvent] = []
    for pub in publications:
        if not pub.id:
            continue
        if not pub.doi:
            event = VerificationEvent(
                publication_id=pub.id,
                provider="crossref",
                status=VerificationStatus.UNVERIFIED,
                detail="missing DOI",
            )
        else:
            event = verify(
                pub.doi,
                mailto=mailto,
                publication_id=pub.id,
            )
        saved = store.save_verification_event(event)
        if saved.status == VerificationStatus.VERIFIED:
            pub.metadata_verified = True
            store.save_publication(pub)
        events.append(saved)
    return events
