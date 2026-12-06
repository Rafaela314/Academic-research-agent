"""LLM-backed screening in batches (fail-hard when LLM enabled)."""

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
    """Parse a JSON array; recover complete objects from truncated output."""
    text = text.strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        pass
    match = re.search(r"\[[\s\S]*\]", text)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass
    # Truncated array: keep fully closed {...} objects
    objects: list[dict] = []
    for raw in re.findall(r"\{[^{}]*\}", text):
        try:
            item = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            objects.append(item)
    return objects


def _screen_batch(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    pubs: list[Publication],
    settings: Settings,
    budget: LlmBudget,
    pico: PicoLite | None,
    now: datetime,
) -> list[RunPublication]:
    catalog = [
        {
            "publication_id": p.id,
            "title": p.title,
            "abstract": (p.abstract or "")[:250],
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
                "(relevant|irrelevant|needs_review), reason (short)."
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
    raw = chat_with_retries(
        messages, settings=settings, budget=budget, stage="screen"
    )
    items = _extract_json_array(raw)
    by_id = {i.get("publication_id"): i for i in items if isinstance(i, dict)}
    parsed = sum(1 for p in pubs if p.id in by_id)
    if parsed == 0:
        raise ValueError(
            "screen returned no parseable decisions "
            f"(batch_size={len(pubs)}, response_chars={len(raw)})"
        )
    results: list[RunPublication] = []
    for pub in pubs:
        item = by_id.get(pub.id) or {}
        status = _STATUS.get(str(item.get("status", "")).lower())
        if status is None:
            status = ScreeningStatus.NEEDS_REVIEW
            reason = "llm_screen_unparsed"
        else:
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

    batch_size = settings.llm_screen_batch_size
    now = datetime.now(timezone.utc)
    results: list[RunPublication] = []
    try:
        for start in range(0, len(pubs), batch_size):
            batch = pubs[start : start + batch_size]
            print(
                f"[run {run_id[:8]}] screen batch "
                f"{start // batch_size + 1} "
                f"({len(batch)} papers)…",
                flush=True,
            )
            results.extend(
                _screen_batch(
                    store=store,
                    run_id=run_id,
                    question=question,
                    pubs=batch,
                    settings=settings,
                    budget=budget,
                    pico=pico,
                    now=now,
                )
            )
        return results
    except (BudgetExhausted, LlmFailure, ValueError, json.JSONDecodeError) as exc:
        log_llm_failure(store, run_id=run_id, stage="screen", exc=exc)
        if isinstance(exc, LlmFailure):
            raise
        raise LlmFailure("screen", str(exc), cause=exc) from exc
