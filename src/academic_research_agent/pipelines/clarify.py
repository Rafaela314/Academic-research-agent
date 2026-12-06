"""Clarify question into PICO-lite scope (heuristic PoC)."""

from __future__ import annotations

import re

from academic_research_agent.models import PicoLite, ResearchRun

_OUTCOME_HINTS = ("learning", "achievement", "engagement", "equity", "outcome")
_POPULATION_HINTS = ("k-12", "k12", "school", "student", "teacher", "learner")
_INTERVENTION_HINTS = ("ai", "tutor", "tutoring", "intelligent tutoring", "its")


def _find_hint(text: str, hints: tuple[str, ...]) -> str | None:
    lower = text.lower()
    hits = [h for h in hints if h in lower]
    return ", ".join(sorted(set(hits), key=lower.index)) if hits else None


def clarify_question(question: str) -> ResearchRun:
    """Build a ResearchRun stub with PICO-lite fields from lexical hints."""
    q = question.strip()
    pico = PicoLite(
        population=_find_hint(q, _POPULATION_HINTS),
        intervention=_find_hint(q, _INTERVENTION_HINTS),
        comparator=None,
        outcomes=[h for h in _OUTCOME_HINTS if h in q.lower()],
        exclusions=[],
    )
    themes = [
        part.strip()
        for part in re.split(r"[;,/]| and ", q)
        if len(part.strip()) > 3
    ][:5]
    clarified = q
    if pico.population or pico.intervention:
        clarified = (
            f"{q} "
            f"[PICO-lite: population={pico.population or 'unspecified'}; "
            f"intervention={pico.intervention or 'unspecified'}; "
            f"outcomes={', '.join(pico.outcomes) or 'unspecified'}]"
        )
    return ResearchRun(
        research_question=q,
        clarified_question=clarified,
        themes=themes or [q],
        exclusions=list(pico.exclusions),
        pico=pico,
    )
