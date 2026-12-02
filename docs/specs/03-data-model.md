# Spec 03 — Data Model

Structured, JSON-serializable (+ SQLite). No invented metadata.

## Entities

**ResearchQuestion** — raw prompt, clarified question, themes, time window, exclusions

**SearchPlan** — `{ source, query, filters?, limit }` — PoC source: `openalex` (later: eric, europe_pmc)

**Paper** — id, doi?, title, abstract?, authors, year?, venue?, source, source_ids, url?

**ScreeningDecision** — paper_id, include|exclude, reason, theme_tags

**Claim** — paper_id, statement, theme_tags, limitations, is_inference

**ThemeMap** — themes, tensions, gaps, insufficient_evidence flags

**BibliographyEntry** — doi?, title, authors, year?, venue?, verification_status (`verified`|`unverified`|`failed`), display_citation

**DraftDocument** — sections from `AGENTS.md` + bibliography + markdown

**RunLog** — steps, query revisions, retries, **stop_reason**

**PipelineState** — question, plan, papers, screening, claims, theme_map, draft?, errors, status, run_log

## Invariants
- Never fabricate DOI/title/year
- Crossref miss ⇒ not `verified`
- Dedup: DOI → normalized title (+ year)
- PoC completed run must show OpenAlex retrieval + Crossref attempts + stop_reason
