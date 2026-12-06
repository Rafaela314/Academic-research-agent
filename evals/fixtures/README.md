# Gold abstract fixtures

Human-labelled set for PoC screening metrics (recall / precision / F1).

## Rules
- Use **real** papers (OpenAlex / publisher pages).
- Do **not** invent titles, DOIs, or abstracts.
- Keep one fixed `eval_question` for the whole set.
- Target size: ~20 items (seed has 4).

## How to expand
1. Run OpenAlex search for the eval question (and a few off-topic queries for negatives).
2. Copy `doi`, `title`, `abstract` (when available), `publication_year`.
3. Set `relevant` to `true` / `false` yourself.
4. Optionally add `theme_tags`.
5. Re-run `python -m evals.run_eval`.

## Matching
Eval matching prefers DOI; falls back to normalized title.
