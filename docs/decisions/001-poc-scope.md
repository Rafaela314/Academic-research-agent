# Decision 001 — PoC scope (professor feedback)

**Status:** accepted  
**Date:** 2026-03-02

## Context
Initial plan used OpenAlex + ERIC + Europe PMC + Crossref. Feedback: start small.

## Decision (PoC / v1)
- **Stack:** OpenAlex + Crossref
- **Retrieval:** OpenAlex (initial retrieval scope)
- **Verification:** Crossref (required)
- **Storage:** SQLite as a local file (no Docker)
- **Control loop:** ReAct with limits, retries, and human review
- **Prompt:** fixed prompt; clear stopping criteria
- **Adaptation:** agent must visibly adapt (e.g. revise query when results are poor) and **log why it stops**
- **Evals:** recall on ~20 labelled abstracts; duplicate rate; Crossref verification count
- **Out of PoC:** self-evaluation, automatic prompt rewriting

## Consequences
- Write-ups must state OpenAlex-only as **initial scope**
- Code should keep source adapters pluggable so ERIC / Europe PMC can be added later without redesign
- Self-evaluation remains documented as future work only

## Future (deferred, not forgotten)

| Item | When / note |
|---|---|
| ERIC | Education-focused retrieval (after OpenAlex path is stable) |
| Europe PMC | Biomedical + accessible full texts |
| Multi-source merge/dedupe across APIs | Needed once 2+ retrieval sources exist |
| Self-evaluation | Critique draft/retrieval quality mid-run |
| Prompt rewriting | Auto-improve system/user prompts from run feedback |
| Docker | Optional later; not required for SQLite file DB |
| Empirical IMRaD mode | Only with real data |
| Colab notebook entrypoint | After local CLI works |
