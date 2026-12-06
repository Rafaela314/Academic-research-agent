"""LLM-backed synthesis (fail-hard when LLM enabled)."""

from __future__ import annotations

import json
import re

from academic_research_agent.config import Settings
from academic_research_agent.models import (
    Claim,
    Publication,
    RunPublication,
    ScreeningStatus,
    ThemeMap,
)
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.pipelines.llm_fallback import log_llm_failure
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import LlmFailure, chat_with_retries


def _extract_json_object(text: str) -> dict:
    text = text.strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return {}
        data = json.loads(match.group(0))
        return data if isinstance(data, dict) else {}


def synthesize_evidence_llm(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    publications: list[Publication],
    screening: list[RunPublication],
    settings: Settings,
    budget: LlmBudget,
) -> tuple[list[Claim], ThemeMap]:
    by_id = {p.id: p for p in publications if p.id}
    relevant = [
        s for s in screening if s.screening_status == ScreeningStatus.RELEVANT
    ]
    payload = []
    for link in relevant:
        pub = by_id.get(link.publication_id)
        if not pub:
            continue
        payload.append(
            {
                "publication_id": pub.id,
                "title": pub.title,
                "abstract": (pub.abstract or "")[:500],
            }
        )

    # No relevant papers: evidence gap, not an LLM failure.
    if not payload:
        theme_map = store.save_theme_map(
            ThemeMap(
                run_id=run_id,
                themes=[],
                tensions=[],
                gaps=[f"Broader coverage needed for: {question}"],
                insufficient_evidence=[
                    "[INSUFFICIENT EVIDENCE] No publications screened as relevant."
                ],
            )
        )
        return [], theme_map

    messages = [
        {
            "role": "system",
            "content": (
                "Extract claims for a narrative review. "
                "JSON object only with keys: claims "
                "[{publication_id, statement, theme_tags, is_inference}], "
                "themes [{name, summary}], tensions [{description}], "
                "gaps [str], insufficient_evidence [str]. "
                "Never invent DOIs or paper titles."
            ),
        },
        {
            "role": "user",
            "content": f"Question: {question}\nPapers: {json.dumps(payload)}",
        },
    ]

    try:
        raw = chat_with_retries(
            messages, settings=settings, budget=budget, stage="synthesize"
        )
        data = _extract_json_object(raw)
        claims: list[Claim] = []
        for item in data.get("claims") or []:
            if not isinstance(item, dict):
                continue
            statement = str(item.get("statement") or "").strip()
            if not statement:
                continue
            claims.append(
                store.save_claim(
                    Claim(
                        run_id=run_id,
                        publication_id=item.get("publication_id"),
                        statement=statement[:800],
                        theme_tags=list(item.get("theme_tags") or []),
                        is_inference=bool(item.get("is_inference", False)),
                    )
                )
            )
        theme_map = store.save_theme_map(
            ThemeMap(
                run_id=run_id,
                themes=list(data.get("themes") or []),
                tensions=list(data.get("tensions") or []),
                gaps=[str(g) for g in (data.get("gaps") or [])],
                insufficient_evidence=[
                    str(x) for x in (data.get("insufficient_evidence") or [])
                ],
            )
        )
        if not claims and not theme_map.themes:
            raise ValueError("empty LLM synthesis")
        return claims, theme_map
    except (BudgetExhausted, LlmFailure, ValueError, json.JSONDecodeError) as exc:
        log_llm_failure(store, run_id=run_id, stage="synthesize", exc=exc)
        if isinstance(exc, LlmFailure):
            raise
        raise LlmFailure("synthesize", str(exc), cause=exc) from exc
