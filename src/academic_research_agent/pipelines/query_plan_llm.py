"""LLM-generated multi-theme OpenAlex query plan."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from academic_research_agent.config import Settings
from academic_research_agent.models import PicoLite, RunEvent
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.pipelines.llm_fallback import log_llm_failure
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import LlmFailure, chat_with_retries


@dataclass(frozen=True)
class ThemeQuery:
    name: str
    query: str
    rationale: str = ""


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


def _clamp_themes(raw: list) -> list[ThemeQuery]:
    themes: list[ThemeQuery] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        query = str(item.get("query") or "").strip()
        rationale = str(item.get("rationale") or "").strip()
        if not name or not query:
            continue
        themes.append(
            ThemeQuery(name=name[:80], query=query[:300], rationale=rationale[:300])
        )
        if len(themes) >= 5:
            break
    return themes


def build_query_plan_llm(
    *,
    store: SQLiteStore,
    run_id: str,
    question: str,
    settings: Settings,
    budget: LlmBudget,
    pico: PicoLite | None = None,
) -> list[ThemeQuery]:
    """Ask the LLM for 3–5 theme-scoped OpenAlex search strings."""
    pico_txt = pico.model_dump() if pico else {}
    messages = [
        {
            "role": "system",
            "content": (
                "You plan literature searches for a narrative review. "
                "Return JSON only: "
                '{"themes":[{"name":str,"query":str,"rationale":str}]}. '
                "Produce 3 to 5 complementary OpenAlex search queries covering "
                "distinct angles (population, intervention, outcomes, mechanisms, "
                "reviews). Queries must be concise keyword strings, not full sentences. "
                "Include at least one theme with Spanish keywords when Spanish "
                "is in the allowed languages (e.g. videojuegos dislexia lectura). "
                "Do not invent paper titles or DOIs."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Question: {question}\n"
                f"PICO-lite: {json.dumps(pico_txt)}\n"
                f"Allowed languages: {', '.join(settings.openalex_language_list())}\n"
                "Return 3-5 themes."
            ),
        },
    ]

    try:
        raw = chat_with_retries(
            messages, settings=settings, budget=budget, stage="query_plan"
        )
        data = _extract_json_object(raw)
        themes = _clamp_themes(list(data.get("themes") or []))
        if len(themes) < 3:
            raise ValueError(
                f"query plan need 3–5 themes, got {len(themes)}"
            )
        store.save_run_event(
            RunEvent(
                run_id=run_id,
                step="query_plan",
                tool_name="llm",
                message=f"themes={len(themes)}",
                payload={
                    "themes": [
                        {
                            "name": t.name,
                            "query": t.query,
                            "rationale": t.rationale,
                        }
                        for t in themes
                    ]
                },
            )
        )
        return themes
    except (BudgetExhausted, LlmFailure, ValueError, json.JSONDecodeError) as exc:
        log_llm_failure(store, run_id=run_id, stage="query_plan", exc=exc)
        if isinstance(exc, LlmFailure):
            raise
        raise LlmFailure("query_plan", str(exc), cause=exc) from exc
