# Spec 06 — PICO-lite + PRISMA counts

Lightweight framing for narrative-review PoC. Not a full systematic review.

## PICO-lite
Optional structured scope on each research run:

| Field | Required | Role |
|---|---|---|
| population | recommended | Who / what setting |
| intervention | recommended | Focal approach or technology |
| comparator | optional | Alternative / control |
| outcomes | recommended | Effects or constructs of interest |
| exclusions | optional | Out-of-scope boundaries |

Storage: `research_runs.pico_json` (JSON object).
Used to: clarify question, shape OpenAlex queries, bias screening tokens,
and render a "Scope (PICO-lite)" subsection in the draft.

## PRISMA-inspired counts
Numeric flow only (no official PRISMA checklist/flowchart asset):

- identified_openalex
- after_dedupe
- screened
- relevant
- irrelevant
- needs_review
- included_in_synthesis
- crossref_verified
- crossref_unverified

Persist on stop via `run_events` (`step=prisma_counts`) and summarize in the draft.

## Non-goals
- PRISMA 2020 checklist completion
- Protocol registration
- Dual independent screening
- Meta-analysis / risk-of-bias tools
