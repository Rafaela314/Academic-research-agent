"""LLM-backed narrative draft (fail-hard when LLM enabled)."""

from __future__ import annotations

import json
from pathlib import Path

from academic_research_agent.config import Settings
from academic_research_agent.models import Claim, Draft, PicoLite, Publication, ThemeMap
from academic_research_agent.pipelines.draft import _ref_line
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.pipelines.llm_fallback import log_llm_failure
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import LlmFailure, chat_with_retries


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
        markdown = chat_with_retries(
            messages, settings=settings, budget=budget, stage="draft"
        )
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
    except (BudgetExhausted, LlmFailure, ValueError, OSError) as exc:
        log_llm_failure(store, run_id=run_id, stage="draft", exc=exc)
        if isinstance(exc, LlmFailure):
            raise
        raise LlmFailure("draft", str(exc), cause=exc) from exc
