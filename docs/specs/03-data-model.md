# Spec 03 — Data Model

Structured Pydantic models + SQLite. No invented metadata.
Pipeline state is mapped to tables (not a single opaque blob).

## SQLite tables (PoC B+)

| Table | Role |
|---|---|
| `research_runs` | Run header: question, scope, status, stop_reason |
| `search_queries` | Queries + revisions (`revision_of`) |
| `publications` | Canonical paper metadata |
| `run_publications` | Screening decision per run |
| `claims` | Extracted / inferred claims |
| `theme_maps` | Themes, tensions, gaps (one row per run) |
| `drafts` | Narrative review output |
| `verification_events` | Crossref attempts |
| `run_events` | ReAct / tool log |
| `eval_runs` | Evaluation batch |
| `eval_gold_items` | Labelled abstracts (~20) |
| `eval_run_results` | recall, precision, duplicate_rate, crossref counts |

## Entity fields (summary)

**Publication** — doi?, title, abstract?, authors, publication_year?, journal?, source_url?, source_api, source_ids, metadata_verified, created_at

**ResearchRun** — research_question, clarified_question?, themes, time_window?, exclusions, status, stop_reason?, model_name?, max_steps, created_at

**SearchQuery** — run_id, query_text, source_api, revision_of?, results_count, created_at

**RunPublication** — run_id, publication_id, screening_status, screening_reason, theme_tags, reviewed_by_human, screened_at?

**Claim** — run_id, publication_id?, statement, theme_tags, limitations, is_inference

**ThemeMap** — run_id, themes, tensions, gaps, insufficient_evidence

**Draft** — run_id, title, markdown_path?, markdown, sections, created_at

**VerificationEvent** — publication_id, provider (`crossref`), status (`verified`|`unverified`|`failed`), detail?, checked_at

**RunEvent** — run_id, step, tool_name?, message, payload?, created_at

**EvalRun** — name, notes?, created_at

**EvalGoldItem** — doi?, title, abstract?, relevant, theme_tags?

**EvalRunResult** — eval_run_id, research_run_id?, metric_name, metric_value, details?, created_at

## Invariants
- Never fabricate DOI/title/year
- Crossref miss ⇒ verification status not `verified`
- Dedup: DOI → normalized title (+ year)
- Completed research run records OpenAlex retrieval attempts + Crossref attempts + stop_reason
- Eval metrics live in `eval_run_results` (written by eval scripts, not the ReAct loop)
