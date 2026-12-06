"""Narrative review draft generator (template-based PoC)."""

from __future__ import annotations

from pathlib import Path

from academic_research_agent.models import (
    Claim,
    Draft,
    PicoLite,
    Publication,
    ThemeMap,
)
from academic_research_agent.pipelines.prisma_counts import format_counts_markdown
from academic_research_agent.store import SQLiteStore

REQUIRED_SECTIONS = [
    ("abstract", "Abstract"),
    ("introduction", "Introduction"),
    ("background", "Background / Context"),
    ("thematic_synthesis", "Thematic Synthesis"),
    ("cross_cutting_discussion", "Cross-cutting Discussion"),
    ("gaps_future_directions", "Gaps & Future Directions"),
    ("conclusion", "Conclusion"),
    ("references", "References"),
]


def _ref_line(pub: Publication) -> str:
    authors = ", ".join(pub.authors) if pub.authors else "Unknown"
    year = pub.publication_year or "n.d."
    doi = f" doi:{pub.doi}" if pub.doi else ""
    verified = " [verified]" if pub.metadata_verified else " [UNVERIFIED]"
    return f"- {authors} ({year}). {pub.title}.{doi}{verified}"


def _pico_block(pico: PicoLite | None) -> str:
    if pico is None:
        return "PICO-lite not set."
    return (
        f"- Population: {pico.population or 'unspecified'}\n"
        f"- Intervention: {pico.intervention or 'unspecified'}\n"
        f"- Comparator: {pico.comparator or 'unspecified'}\n"
        f"- Outcomes: {', '.join(pico.outcomes) or 'unspecified'}\n"
        f"- Exclusions: {', '.join(pico.exclusions) or 'none'}"
    )


def build_draft(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    publications: list[Publication],
    claims: list[Claim],
    theme_map: ThemeMap,
    stop_outcome: str,
    pico: PicoLite | None = None,
    prisma_counts: dict[str, int] | None = None,
    output_dir: str | Path = "data/processed",
) -> Draft:
    limitations = list(theme_map.insufficient_evidence)
    if stop_outcome == "partial":
        limitations.append(
            "PARTIAL run: execution limits or evidence gaps; "
            "reaching a limit does not imply sufficient scientific evidence."
        )

    claim_lines = "\n".join(f"- {c.statement}" for c in claims) or (
        "[INSUFFICIENT EVIDENCE] No claims extracted."
    )
    gap_lines = "\n".join(f"- {g}" for g in theme_map.gaps) or "- None noted."
    lim_lines = "\n".join(f"- {x}" for x in limitations) or "- None noted."
    refs = "\n".join(_ref_line(p) for p in publications) or "- No references."
    counts_block = format_counts_markdown(prisma_counts or {})

    sections = {
        "abstract": f"Narrative review draft for: {question}",
        "introduction": f"This draft explores: {question}",
        "background": (
            "### Scope (PICO-lite)\n"
            f"{_pico_block(pico)}\n\n"
            "### Search flow counts (PRISMA-inspired)\n"
            f"{counts_block}\n\n"
            "Background synthesized from retrieved OpenAlex literature."
        ),
        "thematic_synthesis": claim_lines,
        "cross_cutting_discussion": lim_lines,
        "gaps_future_directions": gap_lines,
        "conclusion": (
            "Findings are provisional and depend on screening and source coverage."
        ),
        "references": refs,
    }

    title = f"Narrative review: {question}"
    parts = [f"# {title}", ""]
    for key, heading in REQUIRED_SECTIONS:
        parts.extend([f"## {heading}", sections[key], ""])
    markdown = "\n".join(parts)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{run_id}.md"
    path.write_text(markdown, encoding="utf-8")

    return store.save_draft(
        Draft(
            run_id=run_id,
            title=title,
            markdown_path=str(path),
            markdown=markdown,
            sections=sections,
        )
    )
