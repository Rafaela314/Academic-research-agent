# Spec 05 — Stop criteria

Aligned with report section B.2. See also `docs/decisions/001-poc-scope.md`.

## Outcomes

### COMPLETED (`status=completed`)
All of:
1. At least one OpenAlex query was executed and logged
2. Every retrieved publication in the run is screened as `relevant`, `irrelevant`, or `needs_review`
3. If any `relevant`: claims + theme map + draft are stored
4. Crossref verification attempted for every publication with a DOI
5. Draft contains required narrative-review sections

`stop_reason`: `draft_completed`

### PARTIAL (`status=partial`)
Any of:
- `max_steps` / `max_query_revisions` / `max_retries` reached before COMPLETED
- Too little evidence to support a full review (`insufficient_evidence`)
- Unresolved `needs_review` items when human oversight is required (`awaiting_human_review`)
- LLM stage failed after retries but some publications were already retrieved (`llm_failure`)
- LLM call/token budget exhausted (`llm_budget_exhausted`)

Keep available findings. Draft (if any) must state limitations explicitly.
Reaching a limit ≠ sufficient scientific evidence.

### FAILED (`status=failed`)
- `empty_question`
- `openalex_failure` (no usable retrieval)
- `llm_failure` (LLM failed before usable retrieval/output when nothing salvageable)
- `storage_failure`

## Configurable limits
`MAX_STEPS`, `MAX_QUERY_REVISIONS`, `MAX_RETRIES`, `LLM_MAX_RETRIES` (env / settings)
