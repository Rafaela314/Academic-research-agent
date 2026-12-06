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

_CRITERION_KEYS = (
    "population",
    "intervention",
    "outcomes",
    "evidence_type",
    "link",
)

SCREEN_SYSTEM = (
    "You screen academic publications for a narrative review using five "
    "Yes/No/Unclear criteria on title+abstract only.\n"
    "Criteria:\n"
    "1) population — children with dyslexia or dyslexia-related reading "
    "difficulties?\n"
    "2) intervention — video games or game-based digital interventions?\n"
    "3) outcomes — reading-related outcomes (accuracy, fluency, speed, "
    "decoding, or comprehension)?\n"
    "4) evidence_type — empirical findings or systematic synthesis of "
    "research?\n"
    "5) link — direct relationship between the intervention and "
    "reading-related outcomes?\n"
    "Classification rule:\n"
    "- all five Yes → status relevant\n"
    "- any No → status irrelevant\n"
    "- no No but at least one Unclear → status needs_review\n"
    "Reply with a JSON array only. Each item must include:\n"
    "publication_id, status (relevant|irrelevant|needs_review), "
    "reason (short), criteria "
    '{"population":"Yes|No|Unclear",'
    '"intervention":"Yes|No|Unclear",'
    '"outcomes":"Yes|No|Unclear",'
    '"evidence_type":"Yes|No|Unclear",'
    '"link":"Yes|No|Unclear"}.'
)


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


def _norm_answer(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"yes", "y", "true"}:
        return "Yes"
    if text in {"no", "n", "false"}:
        return "No"
    if text in {"unclear", "u", "unknown", "maybe"}:
        return "Unclear"
    return None


def status_from_criteria(criteria: dict | None) -> ScreeningStatus | None:
    """Apply the 5-criteria rule; None if criteria incomplete."""
    if not isinstance(criteria, dict):
        return None
    answers = [_norm_answer(criteria.get(k)) for k in _CRITERION_KEYS]
    if any(a is None for a in answers):
        return None
    if any(a == "No" for a in answers):
        return ScreeningStatus.IRRELEVANT
    if any(a == "Unclear" for a in answers):
        return ScreeningStatus.NEEDS_REVIEW
    return ScreeningStatus.RELEVANT


def _reason_from_item(item: dict, status: ScreeningStatus) -> str:
    criteria = item.get("criteria") if isinstance(item.get("criteria"), dict) else {}
    bits = []
    for key in _CRITERION_KEYS:
        ans = _norm_answer(criteria.get(key))
        if ans:
            bits.append(f"{key}={ans}")
    base = str(item.get("reason") or "").strip()
    if bits and base:
        return f"{base} [{', '.join(bits)}]"[:500]
    if bits:
        return f"criteria: {', '.join(bits)}"[:500]
    return base or f"llm_screen:{status.value}"


def predict_screening_batch(
    *,
    question: str,
    pubs: list[Publication],
    settings: Settings,
    budget: LlmBudget,
    pico: PicoLite | None = None,
) -> dict[str, tuple[ScreeningStatus, str]]:
    """LLM-screen a batch; return publication_id → (status, reason). No DB writes."""
    catalog = [
        {
            "publication_id": p.id,
            "title": p.title,
            "abstract": (p.abstract or "")[:250],
        }
        for p in pubs
        if p.id
    ]
    if not catalog:
        return {}
    pico_txt = pico.model_dump() if pico else {}
    messages = [
        {"role": "system", "content": SCREEN_SYSTEM},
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
    parsed = sum(1 for row in catalog if row["publication_id"] in by_id)
    if parsed == 0:
        raise ValueError(
            "screen returned no parseable decisions "
            f"(batch_size={len(catalog)}, response_chars={len(raw)})"
        )
    out: dict[str, tuple[ScreeningStatus, str]] = {}
    for row in catalog:
        pid = str(row["publication_id"])
        item = by_id.get(pid) or by_id.get(row["publication_id"]) or {}
        criteria = item.get("criteria") if isinstance(item.get("criteria"), dict) else {}
        status = status_from_criteria(criteria)
        if status is None:
            status = _STATUS.get(str(item.get("status", "")).lower())
        if status is None:
            status = ScreeningStatus.NEEDS_REVIEW
            reason = "llm_screen_unparsed"
        else:
            reason = _reason_from_item(item, status)
        out[pid] = (status, reason)
    return out


def predict_screening(
    *,
    question: str,
    publications: list[Publication],
    settings: Settings,
    budget: LlmBudget,
    pico: PicoLite | None = None,
    progress_label: str | None = None,
) -> dict[str, tuple[ScreeningStatus, str]]:
    """LLM-screen publications in batches; no DB writes."""
    pubs = [p for p in publications if p.id]
    if not pubs:
        return {}
    batch_size = settings.llm_screen_batch_size
    decisions: dict[str, tuple[ScreeningStatus, str]] = {}
    for start in range(0, len(pubs), batch_size):
        batch = pubs[start : start + batch_size]
        if progress_label:
            print(
                f"[{progress_label}] screen batch "
                f"{start // batch_size + 1} "
                f"({len(batch)} papers)…",
                flush=True,
            )
        decisions.update(
            predict_screening_batch(
                question=question,
                pubs=batch,
                settings=settings,
                budget=budget,
                pico=pico,
            )
        )
    return decisions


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

    now = datetime.now(timezone.utc)
    try:
        decisions = predict_screening(
            question=question,
            publications=pubs,
            settings=settings,
            budget=budget,
            pico=pico,
            progress_label=f"run {run_id[:8]}",
        )
        results: list[RunPublication] = []
        for pub in pubs:
            assert pub.id is not None
            status, reason = decisions.get(
                pub.id, (ScreeningStatus.NEEDS_REVIEW, "llm_screen_unparsed")
            )
            results.append(
                store.save_run_publication(
                    RunPublication(
                        run_id=run_id,
                        publication_id=pub.id,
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
