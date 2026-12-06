# Spec 07 — LLM integration (Qwen3-8B)

PoC uses a real LLM for theme query planning, screening batches,
synthesis, and drafting. Academic APIs stay non-LLM.

## Default stack
- Provider: OpenAI-compatible endpoint
- Local recommended: Ollama + `qwen3:8b`
- Base URL: `http://localhost:11434/v1`
- API key: placeholder (`ollama`) for local; real key only if using a hosted endpoint

## Where LLM is used
| Stage | Calls (budget-friendly) |
|---|---|
| query plan (multi-theme OpenAlex) | 1 |
| screen (batched) | 1 |
| synthesize | 1 |
| draft | 1 |

OpenAlex HTTP search and Crossref verify never call the LLM.
When `LLM_ENABLED=false`, retrieval falls back to a single heuristic query
and screen/synth/draft use non-LLM heuristics (demo only — not a valid PoC cycle).

## Budget controls (env)
- `LLM_MAX_CALLS_PER_RUN`
- `LLM_MAX_INPUT_TOKENS` / `LLM_MAX_OUTPUT_TOKENS`
- `LLM_TEMPERATURE`
- `LLM_MAX_RETRIES` (default 2; transient empty/HTTP errors)
- `LLM_TIMEOUT_SECONDS` (default 180; local Qwen needs headroom)
- `LLM_SCREEN_BATCH_SIZE` (default 8; avoids truncated JSON)
- `LLM_MAX_PUBLICATIONS` (default 20; cap after multi-theme merge)
- `LLM_MAX_COST_USD` (0 for local; enforced if usage reports cost)

## Failure policy (fail-hard)
- Retry transient LLM errors up to `LLM_MAX_RETRIES`, then **fail hard**.
- No heuristic screen/synth/draft when `LLM_ENABLED=true`.
- On exhaustion: `stop_reason=llm_failure` (`failed` if no pubs yet, else `partial`).
- On budget exhaustion: `status=partial`, `stop_reason=llm_budget_exhausted`.
- Valid PoC cycles require `llm_calls > 0` and no `llm_failure`.

## Logging
Each LLM call logs to `run_events`: model, tokens in/out, estimated cost, stage,
and the exact `messages` + `response` (inside the `llm_usage` payload events).
Failures log as `llm_failure_<stage>`.

For easy audit, the same payload is written per call under:

`data/processed/prompts/<run_id>/<NN>_<stage>.json`

OpenAlex query text remains in `search_queries` / retrieve `run_events`
(with `theme` in payload for multi-theme runs).

## Non-goals
- Google Colab
- Multi-model routing
- Prompt rewriting / self-eval loops
