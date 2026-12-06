"""PRISMA-inspired flow counts (numeric only)."""

from __future__ import annotations

from academic_research_agent.models import (
    RunEvent,
    RunPublication,
    ScreeningStatus,
    VerificationEvent,
    VerificationStatus,
)
from academic_research_agent.store import SQLiteStore


def compute_prisma_counts(
    *,
    identified: int,
    after_dedupe: int,
    screening: list[RunPublication],
    claims_count: int,
    verifications: list[VerificationEvent],
) -> dict[str, int]:
    relevant = sum(
        1 for s in screening if s.screening_status == ScreeningStatus.RELEVANT
    )
    irrelevant = sum(
        1 for s in screening if s.screening_status == ScreeningStatus.IRRELEVANT
    )
    needs_review = sum(
        1 for s in screening if s.screening_status == ScreeningStatus.NEEDS_REVIEW
    )
    verified = sum(
        1 for v in verifications if v.status == VerificationStatus.VERIFIED
    )
    unverified = sum(
        1
        for v in verifications
        if v.status in {VerificationStatus.UNVERIFIED, VerificationStatus.FAILED}
    )
    return {
        "identified_openalex": identified,
        "after_dedupe": after_dedupe,
        "screened": len(screening),
        "relevant": relevant,
        "irrelevant": irrelevant,
        "needs_review": needs_review,
        "included_in_synthesis": claims_count,
        "crossref_verified": verified,
        "crossref_unverified": unverified,
    }


def log_prisma_counts(
    *,
    store: SQLiteStore,
    run_id: str,
    counts: dict[str, int],
) -> RunEvent:
    return store.save_run_event(
        RunEvent(
            run_id=run_id,
            step="prisma_counts",
            message="PRISMA-inspired flow counts",
            payload=counts,
        )
    )


def format_counts_markdown(counts: dict[str, int]) -> str:
    lines = ["| Stage | N |", "|---|---|"]
    labels = [
        ("identified_openalex", "Identified (OpenAlex)"),
        ("after_dedupe", "After dedupe"),
        ("screened", "Screened"),
        ("relevant", "Relevant"),
        ("irrelevant", "Irrelevant"),
        ("needs_review", "Needs review"),
        ("included_in_synthesis", "Included in synthesis"),
        ("crossref_verified", "Crossref verified"),
        ("crossref_unverified", "Crossref unverified/failed"),
    ]
    for key, label in labels:
        lines.append(f"| {label} | {counts.get(key, 0)} |")
    return "\n".join(lines)
