"""LLM-backed narrative draft with template fallback."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from academic_research_agent.config import Settings
from academic_research_agent.models import Claim, Draft, PicoLite, Publication, ThemeMap
from academic_research_agent.pipelines.draft import _ref_line, build_draft
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.pipelines.llm_fallback import log_llm_fallback
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import chat


def build_draft_llm(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    publications: list[Publication],
    claims: list[Claim],
    theme_map: ThemeMap,
    stop_outcome: str,
    settings: Settings,
    budget: LlmBudget,
    pico: PicoLite | None = None,
    prisma_counts: dict[str, int] | None = None,
    output_dir: str | Path = "data/processed",
) -> Draft:
    refs = "\n".join(_ref_line(p) for p in publications) or "- No references."
    evidence = {
        "claims": [c.statement for c in claims],
        "themes": theme_map.themes,
        "gaps": theme_map.gaps,
        "insufficient_evidence": theme_map.insufficient_evidence,
        "pico": pico.model_dump() if pico else {},
        "prisma_counts": prisma_counts or {},
        "stop_outcome": stop_outcome,
    }
    messages = [
        {
            "role": "system",
            "content": (
                "Write a narrative review in Markdown. "
                "Use ONLY provided evidence. Never invent citations/DOIs. "
                "Required sections: Abstract, Introduction, Background / Context, "
                "Thematic Synthesis, Cross-cutting Discussion, "
                "Gaps & Future Directions, Conclusion, References. "
                "In Background include PICO-lite and PRISMA-inspired counts. "
                "Mark thin evidence with [INSUFFICIENT EVIDENCE]."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Question: {question}\n"
                f"Evidence JSON: {json.dumps(evidence)[:6000]}\n"
                f"References to append verbatim:\n{refs}"
            ),
        },
    ]

    try:
        markdown = chat(messages, settings=settings, budget=budget, stage="draft")
        if "## Abstract" not in markdown and "## Introduction" not in markdown:
            raise ValueError("draft missing required headings")
        if refs.strip() and refs.split("\n")[0] not in markdown:
            markdown = markdown.rstrip() + "\n\n## References\n" + refs + "\n"

        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{run_id}.md"
        path.write_text(markdown, encoding="utf-8")
        return store.save_draft(
            Draft(
                run_id=run_id,
                title=f"Narrative review: {question}",
                markdown_path=str(path),
                markdown=markdown,
                sections={"raw_markdown": markdown},
            )
        )
    except (
        BudgetExhausted,
        ValueError,
        OSError,
        httpx.HTTPError,
        httpx.RequestError,
    ) as exc:
        log_llm_fallback(store, run_id=run_id, stage="draft", exc=exc)
        return build_draft(
            store=store,
            run_id=run_id,
            question=question,
            publications=publications,
            claims=claims,
            theme_map=theme_map,
            stop_outcome=stop_outcome,
            pico=pico,
            prisma_counts=prisma_counts,
            output_dir=output_dir,
        )
