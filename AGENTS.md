# Academic Research Agent

## Mission
Help researchers explore broad, cross-disciplinary questions and produce
evidence-grounded **narrative review / essay** drafts. Prefer wide coverage
first; deeper modes come later.

## PoC scope (v1)
- **Stack:** OpenAlex + Crossref
- **Retrieval:** OpenAlex (initial scope; other corpora later)
- **Verification:** Crossref (required in v1)
- **Storage:** SQLite file (no Docker)
- **Loop:** ReAct with limits, retries, human review
- **Prompt:** fixed; clear stopping criteria
- **Adaptation:** revise search query when results are poor; log stop reason

See `docs/decisions/001-poc-scope.md` for deferred sources and future work.

## Non-goals (PoC)
- Do not invent citations, DOIs, quotes, or paper titles
- Do not write empirical IMRaD Methods/Results with fabricated data
- Do not require ERIC / Europe PMC in v1
- Do not implement self-evaluation or prompt rewriting in v1
- Do not use Semantic Scholar
- Do not bypass paywalls
- Do not use Docker just for SQLite

## Runtime
- Local Python / CLI for PoC
- Google Colab is **future work only** (not required for PoC)
- Secrets via environment variables only
- **Language:** English only in all repo files and agent artifacts

## Default workflow
1. Clarify research question (themes, window, exclusions)
2. Build multi-theme OpenAlex search queries (LLM plan when enabled)
3. Retrieve via OpenAlex per theme; merge + dedupe (revise empty themes)
4. Deduplicate (DOI → normalized title + year)
5. Screen (include/exclude + reason); human review as needed
6. Extract claims + theme tags
7. Synthesize themes, tensions, gaps
8. Draft full narrative review (Markdown)
9. Verify references via Crossref (`UNVERIFIED` if miss)
10. Stop when criteria met; **log why**

## Draft contract
Sections: Title, Abstract, Introduction, Background / Context,
Thematic Synthesis, Cross-cutting Discussion, Gaps & Future Directions,
Conclusion, References.

Rules: cite non-obvious claims; prefer Crossref-verified metadata;
mark `[INSUFFICIENT EVIDENCE]` when thin; no fake experiments.

## Quality bar
- Zero fabricated references
- Visible query adaptation + stop reason in logs
- Crossref attempted on bibliography entries
- PoC evals: recall on labelled set, duplicates, Crossref verify count
