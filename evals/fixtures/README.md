# Eval fixtures

## `gold_abstracts.json`

Human-labelled items for PoC screening and retrieval metrics.

- Keep one fixed `eval_question` for the whole set — must match the iteration-log research question.
- Current question: **Can video games improve reading skills in children with dyslexia?**
- Labels (`relevant`) are human decisions; do not copy agent screening blindly.
- Prefer real DOIs/titles from OpenAlex/Crossref; never invent papers.
- Prefer non-null abstracts when possible (title-only labels make `needs_review` more likely under the 5-criteria rubric).
- Expand toward ~20 items; include clear off-topic negatives.
- Dual annotator + consensus is the project target; document disagreements offline.

## Metrics (`python -m evals.run_eval`)

| Mode | Command | What it measures |
|---|---|---|
| `run` (default) | `python -m evals.run_eval --run-id <id>` | Agent LLM screen vs gold on DOI/title overlap; retrieval hit-rate of gold-relevant papers |
| `agent` | `python -m evals.run_eval --mode agent` | Re-screen full gold with the LLM rubric (needs Ollama) |

Notes:

- Screening **recall** is primary (missed relevant studies hurt more than false includes).
- `needs_review` is **not** counted as predicted relevant.
- Retrieval hit-rate ≠ screening recall (stated limitation in the project write-up).
- There is **no keyword-heuristic eval mode** — this PoC is LLM-only.

## Alignment

| Artifact | Must use same question |
|---|---|
| `evals/fixtures/gold_abstracts.json` → `eval_question` | yes |
| `docs/iteration-log.md` fixed question | yes |
| Agent CLI runs used for Cycle comparison of eval metrics | same question preferred |

Agent runs on other questions are still logged, but `python -m evals.run_eval` only scores against this gold fixture.
