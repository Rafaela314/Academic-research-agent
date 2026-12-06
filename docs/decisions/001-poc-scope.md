# Decision 001 — PoC scope (professor feedback)

**Status:** accepted  
**Date:** 2026-03-02

## Context
Initial plan used OpenAlex + ERIC + Europe PMC + Crossref. Feedback: start small.

## Decision (PoC / v1)
- **Stack:** OpenAlex + Crossref + real LLM (default: local Qwen3-8B via Ollama)
- **Retrieval:** OpenAlex (initial retrieval scope)
- **Verification:** Crossref (required)
- **Storage:** SQLite as a local file (no Docker)
- **Control loop:** ReAct with limits, retries, and human review
- **Prompt:** fixed prompt; clear stopping criteria
- **Adaptation:** agent must visibly adapt (e.g. revise query when results are poor) and **log why it stops**
- **Screening labels:** `relevant` | `irrelevant` | `needs_review` (plus `pending` while open)
- **Evals (PoC):** manual gold labels (~20 abstracts) + objective metrics
  (recall, precision, duplicate rate, Crossref verification count)
  stored in `eval_gold_items` / `eval_run_results`; optional offline
  **LLM-as-a-judge** with a **distinct local model** (`llama3.2:3b` vs generator
  `qwen3:8b`) — see `docs/specs/08-llm-judge.md`
- **Out of PoC:** same-model self-judgment, automatic prompt rewriting,
  rich evidence extraction (intervention type, reading outcomes, field-level validation),
  **Google Colab** (not required for PoC; local CLI only)

## Termination rules (B.2)

| Outcome | `status` | When | Example `stop_reason` |
|---|---|---|---|
| COMPLETED | `completed` | Screening done for retrieved pubs; draft stored; Crossref attempted for DOIs | `draft_completed` |
| PARTIAL | `partial` | Hit limits or evidence gaps; keep findings; document limitations | `max_steps`, `max_query_revisions`, `insufficient_evidence`, `awaiting_human_review` |
| FAILED | `failed` | Critical failure; no usable research output | `openalex_failure`, `storage_failure`, `empty_question` |

Reaching a limit does **not** mean sufficient scientific evidence was obtained.

## Consequences
- Write-ups must state OpenAlex-only as **initial scope**
- Code should keep source adapters pluggable so ERIC / Europe PMC can be added later without redesign
- PoC evaluation is human-labelled + objective metrics; judge is complementary and offline
- Same-model LLM self-judgment is out of scope; distinct-model local judge is allowed ($0)
- Rich evidence extraction remains future work

## Future (deferred, not forgotten)

| Item | When / note |
|---|---|
| ERIC | Education-focused retrieval (after OpenAlex path is stable) |
| Europe PMC | Biomedical + accessible full texts |
| Multi-source merge/dedupe across APIs | Needed once 2+ retrieval sources exist |
| Rich evidence extraction | Intervention type, reading outcomes, reported findings; validate fields against source excerpts |
| Self-evaluation | Critique draft/retrieval quality mid-run (same agent loop) |
| Same-model / paid LLM-as-a-judge | Out of PoC; PoC judge is distinct local model (`08-llm-judge.md`) |
| Prompt rewriting | Auto-improve system/user prompts from run feedback |
| Docker | Optional later; not required for SQLite file DB |
| Empirical IMRaD mode | Only with real data |
| Google Colab notebook entrypoint | **Future work only** — not part of PoC scope or grading path; local Python/CLI is sufficient |
| Production LLM serving (vLLM/TGI/etc.) | Replace Ollama; keep HTTP client. See `002-llm-serving.md` |
| In-process transformers/torch backend | Optional research path only; not default PoC/prod |
| Hugging Face smolagents / ToolCallingAgent | Deferred; PoC uses custom stage-based ReAct orchestrator. See `003-orchestration.md` |
