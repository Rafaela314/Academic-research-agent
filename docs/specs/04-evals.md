# Spec 04 — Evals

Simple PoC checks. Fail closed on citation honesty.

## Must measure
1. **Recall** — on ~20 labelled abstracts (gold set)
2. **Duplicates** — duplicate rate after dedupe
3. **Crossref verify count** — verified / attempted / unverified
4. **No fabricated citations**
5. **Stop reason logged** — every run records why it stopped
6. **Query adaptation** — poor-result runs show at least one revised query (when applicable)

## Out of PoC (document only)
- Self-evaluation of draft/retrieval quality
- Automatic prompt rewriting

## Fixtures
- `evals/fixtures/` — labelled abstract set (~20)
- Smoke prompts: vague question; sparse-evidence question

## Location
`evals/smoke/` — runnable locally (Colab later)
