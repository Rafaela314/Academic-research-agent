# Spec 07 — LLM integration (Qwen3-8B)

PoC uses a real LLM for clarify (optional), screening batches,
synthesis, and drafting. Academic APIs stay non-LLM.

## Default stack
- Provider: OpenAI-compatible endpoint
- Local recommended: Ollama + `qwen3:8b`
- Base URL: `http://localhost:11434/v1`
- API key: placeholder (`ollama`) for local; real key only if using a hosted endpoint

## Where LLM is used
| Stage | Calls (budget-friendly) |
|---|---|
| clarify PICO-lite | 0–1 |
| screen (batched) | 1 |
| synthesize | 1 |
| draft | 1–2 |

Retrieve (OpenAlex) and verify (Crossref) never call the LLM.

## Budget controls (env)
- `LLM_MAX_CALLS_PER_RUN`
- `LLM_MAX_INPUT_TOKENS` / `LLM_MAX_OUTPUT_TOKENS`
- `LLM_TEMPERATURE`
- `LLM_MAX_COST_USD` (0 for local; enforced if usage reports cost)

On budget exhaustion: `status=partial`, `stop_reason=llm_budget_exhausted`,
fallback to heuristic screen/draft so the run still produces artifacts.

## Logging
Each LLM call logs to `run_events`: model, tokens in/out, estimated cost, stage,
and the exact `messages` + `response` (inside the `llm_usage` payload events).

For easy audit, the same payload is written per call under:

`data/processed/prompts/<run_id>/<NN>_<stage>.json`

OpenAlex query text remains in `search_queries` / retrieve `run_events`.

## Non-goals
- Google Colab
- Multi-model routing
- Prompt rewriting / self-eval loops
