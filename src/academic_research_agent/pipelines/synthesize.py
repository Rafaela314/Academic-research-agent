"""Claim extraction and theme map (PoC heuristics; rich evidence later)."""

from __future__ import annotations

from academic_research_agent.models import (
    Claim,
    Publication,
    RunPublication,
    ScreeningStatus,
    ThemeMap,
)
from academic_research_agent.store import SQLiteStore


def synthesize_evidence(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    publications: list[Publication],
    screening: list[RunPublication],
) -> tuple[list[Claim], ThemeMap]:
    by_id = {p.id: p for p in publications if p.id}
    relevant = [
        s for s in screening if s.screening_status == ScreeningStatus.RELEVANT
    ]
    needs_review = [
        s for s in screening if s.screening_status == ScreeningStatus.NEEDS_REVIEW
    ]

    claims: list[Claim] = []
    themes: dict[str, list[str]] = {}

    for link in relevant:
        pub = by_id.get(link.publication_id)
        if pub is None:
            continue
        statement = pub.abstract.strip() if pub.abstract else pub.title
        claim = store.save_claim(
            Claim(
                run_id=run_id,
                publication_id=pub.id,
                statement=statement[:500],
                theme_tags=["general"],
                limitations=[],
                is_inference=False,
            )
        )
        claims.append(claim)
        themes.setdefault("general", []).append(claim.id or "")

    insufficient: list[str] = []
    if len(relevant) == 0:
        insufficient.append(
            "[INSUFFICIENT EVIDENCE] No publications screened as relevant."
        )
    if needs_review:
        insufficient.append(
            f"[INSUFFICIENT EVIDENCE] {len(needs_review)} item(s) marked needs_review."
        )

    theme_map = store.save_theme_map(
        ThemeMap(
            run_id=run_id,
            themes=[
                {
                    "name": name,
                    "summary": f"{len(ids)} claim(s)",
                    "claim_ids": ids,
                }
                for name, ids in themes.items()
            ],
            tensions=[],
            gaps=(
                [f"Broader coverage needed for: {question}"]
                if len(relevant) < 3
                else []
            ),
            insufficient_evidence=insufficient,
        )
    )
    return claims, theme_map
