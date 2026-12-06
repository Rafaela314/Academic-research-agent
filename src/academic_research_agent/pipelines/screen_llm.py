"""LLM-backed screening (fail-hard when LLM enabled)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from academic_research_agent.config import Settings
from academic_research_agent.models import (
    PicoLite,
    Publication,
    RunPublication,
    ScreeningStatus,
)
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.pipelines.llm_fallback import log_llm_failure
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import LlmFailure, chat_with_retries

_STATUS = {
    "relevant": ScreeningStatus.RELEVANT,
    "irrelevant": ScreeningStatus.IRRELEVANT,
    "needs_review": ScreeningStatus.NEEDS_REVIEW,
}


def _extract_json_array(text: str) -> list[dict]:
    text = text.strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        match = re.search(r"\[[\s\S]*\]", text)
        if not match:
            return []
        data = json.loads(match.group(0))
        return data if isinstance(data, list) else []


def screen_publications_llm(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    publications: list[Publication],
    settings: Settings,
    budget: LlmBudget,
    pico: PicoLite | None = None,
) -> list[RunPublication]:
    pubs = [p for p in publications if p.id]
    if not pubs:
        return []

    catalog = [
        {
            "publication_id": p.id,
            "title": p.title,
            "abstract": (p.abstract or "")[:400],
        }
        for p in pubs
    ]
    pico_txt = pico.model_dump() if pico else {}
    messages = [
        {
            "role": "system",
            "content": (
                "You screen papers for a narrative review. "
                "Reply with JSON array only. "
                "Each item: publication_id, status "
                "(relevant|irrelevant|needs_review), reason."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Question: {question}\n"
                f"PICO-lite: {json.dumps(pico_txt)}\n"
                f"Papers: {json.dumps(catalog)}"
            ),
        },
    ]

    try:
        raw = chat_with_retries(
            messages, settings=settings, budget=budget, stage="screen"
        )
        items = _extract_json_array(raw)
        by_id = {i.get("publication_id"): i for i in items if isinstance(i, dict)}
        now = datetime.now(timezone.utc)
        results: list[RunPublication] = []
        for pub in pubs:
            item = by_id.get(pub.id) or {}
            status = _STATUS.get(str(item.get("status", "")).lower())
            if status is None:
                status = ScreeningStatus.NEEDS_REVIEW
            reason = str(item.get("reason") or "llm_screen")
            results.append(
                store.save_run_publication(
                    RunPublication(
                        run_id=run_id,
                        publication_id=pub.id,  # type: ignore[arg-type]
                        screening_status=status,
                        screening_reason=reason,
                        screened_at=now,
                    )
                )
            )
        return results
    except (BudgetExhausted, LlmFailure, ValueError, json.JSONDecodeError) as exc:
        log_llm_failure(store, run_id=run_id, stage="screen", exc=exc)
        if isinstance(exc, LlmFailure):
            raise
        raise LlmFailure("screen", str(exc), cause=exc) from exc
