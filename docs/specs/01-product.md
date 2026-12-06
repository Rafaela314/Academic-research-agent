# Spec 01 — Product

## Summary
Local-first Python agent: broad research question → **narrative review / essay**,
with OpenAlex retrieval and Crossref verification (PoC / v1).

## Primary user
Student/researcher needing a structured literature synthesis draft.

## Jobs to be done
1. Clarify a wide question into themes and scope
2. Plan multi-theme OpenAlex queries (LLM) and retrieve (adapt empty themes)
3. Screen, dedupe, synthesize, draft (LLM fail-hard when enabled)
4. Verify bibliography with Crossref

## PoC in scope
- OpenAlex + Crossref
- SQLite file store (no Docker)
- ReAct loop: limits, retries, human review, fixed prompt, clear stop criteria
- Narrative review draft + screening notes + bib status
- Simple evals (recall on ~20 labelled abstracts, duplicates, Crossref verify count)

## PoC out of scope
- ERIC / Europe PMC (planned later — see `docs/decisions/001-poc-scope.md`)
- Self-evaluation / prompt rewriting
- Semantic Scholar, paywall bypass, Docker-for-SQLite, cloud deploy, polished LaTeX

## Success criteria
- OpenAlex used for retrieval; Crossref for reference checks
- Agent adapts query when results are poor; stop reason logged
- Draft has required sections from `AGENTS.md`
- No fabricated citations

## Future (not PoC)
ERIC, Europe PMC, self-evaluation, prompt rewriting, Google Colab (not required for PoC), empirical mode
