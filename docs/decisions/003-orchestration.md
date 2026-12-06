# Decision 003 — Agent orchestration (custom ReAct vs smolagents)

**Status:** accepted  
**Date:** 2026-03-06

## Context
The initial project write-up foresaw Hugging Face `smolagents` with
`ToolCallingAgent` for tool-calling orchestration. The PoC also needs
auditable stop reasons, token budgets, PICO-lite / PRISMA counts, and
SQLite persistence.

## Decision
- **PoC orchestration:** custom ReAct-style procedural orchestrator in
  `academic_research_agent.agent` with explicit pipeline stages.
- **Tools:** plain Python adapters (`openalex`, `crossref`, `llm_client`),
  not registered through `smolagents`.
- **Out of PoC:** Hugging Face `smolagents` / `ToolCallingAgent` as the
  runtime engine.

## Rationale
A custom loop gives full control over completion/partial/failed termination,
LLM call budgets, query revision logging, and evaluation hooks required by
the PoC protocol. Introducing `smolagents` mid-PoC would add dependency and
abstraction cost without improving OpenAlex/Crossref correctness.

## Consequences
- Write-ups must state that `smolagents` was considered but deferred; the
  PoC implements an explicit stage-based ReAct-style agent instead.
- Tool interfaces should remain swappable so a future `smolagents` (or
  similar) wrapper can call the same adapters.

## Future
- Optional migration to `smolagents.ToolCallingAgent` (or equivalent) for
  freer LLM-driven tool selection, keeping the same OpenAlex/Crossref/SQLite
  backends and stop/budget policies as outer guards.
