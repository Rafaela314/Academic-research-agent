# Decision 002 — LLM serving for PoC vs production

**Status:** accepted  
**Date:** 2026-03-06

## Context
Report stack mentioned `transformers` + `torch` for inference. PoC also needs
`httpx`, `pydantic`, and `sqlite3`. Local Qwen3-8B must run with controlled cost/complexity.

## Decision
- **PoC inference:** Ollama serving `qwen3:8b`, called from Python over HTTP
  (native `/api/chat` with `think: false`).
- **App libraries in PoC:** `httpx` (APIs + LLM HTTP), `pydantic` (validation),
  `sqlite3` (persistence).
- **Not in PoC process:** embedding `transformers`/`torch` inside the agent runtime.

## Rationale
Ollama keeps the PoC focused on research orchestration (OpenAlex, Crossref, ReAct,
screening, drafting) while delegating quantization/runtime to a local server.
The client stays OpenAI/Ollama-compatible so a production inference server can replace
Ollama later without redesigning the pipeline.

## Production direction (future)
Prefer a dedicated inference service (e.g. vLLM / TGI / managed API) rather than
importing `torch` into the request path. A `transformers`/`torch` backend remains
optional for offline research experiments, not the default production path.

## Consequences
- Write-ups should state Ollama as the PoC inference layer and justify deviation
  from in-process `transformers`/`torch`.
- `.env` configures `LLM_BASE_URL` / `LLM_MODEL`; no model weights in the repo.
