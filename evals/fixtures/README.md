# Eval fixtures

## `gold_abstracts.json`

Human-labelled abstracts for PoC screening metrics.

- Keep one fixed `eval_question` for the whole set — must match the iteration-log research question.
- Current question: **Can video games improve reading skills in children with dyslexia?**
- Labels (`relevant`) are human decisions; do not copy agent screening blindly.
- Prefer real DOIs/titles from OpenAlex/Crossref; never invent papers.
- Expand toward ~20 items; include clear off-topic negatives.

## Alignment

| Artifact | Must use same question |
|---|---|
| `evals/fixtures/gold_abstracts.json` → `eval_question` | yes |
| `docs/iteration-log.md` fixed question | yes |
| Agent CLI runs used for Cycle comparison of eval metrics | same question preferred |

Agent runs on other questions are still logged, but `python -m evals.run_eval` only scores against this gold fixture.
