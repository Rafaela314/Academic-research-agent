# Researcher-in-the-loop iteration log

Fixed eval question (keep constant across cycles):

> How are AI tutors used in K-12 education?

Fill one row per cycle. Do not invent papers or metrics.

## Cycle summary table

| Cycle | Date | Run ID | Stop reason | Pubs | Relevant | Needs review | LLM calls | Tokens in/out | Gold n | Precision | Recall | F1 | Dup rate | Crossref verified/attempted | Judge mean (llama3.2:3b) | What changed this cycle | Observation / next lever |
|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | Baseline run (no change) |  |
| 2 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |

## How to fill each cycle

1. Run:
   `python -m academic_research_agent "How are AI tutors used in K-12 education?"`
2. Copy `run_id`, `stop_reason`, counts, `llm_calls`, token totals from the CLI output / SQLite.
3. Update gold labels in `evals/fixtures/gold_abstracts.json` if needed (real papers only).
4. Run:
   `python -m evals.run_eval`
5. Copy precision / recall / f1 / duplicate_rate from the printed metrics.
6. Optional judge ($0, distinct model):
   `python -m evals.llm_judge --run-id <RUN_ID>`
   Copy `judge_mean` (and criteria if needed).
7. Change **one** lever only; write it under “What changed this cycle”.

## Optional qualitative checklist (per cycle)

| Check | Pass? | Note |
|---|---|---|
| Required draft sections present |  |  |
| PICO-lite scope sensible |  |  |
| No fabricated references |  |  |
| UNVERIFIED used when Crossref misses |  |  |
| Limitations / [INSUFFICIENT EVIDENCE] honest |  |  |
| Screening disagreements noted (FP/FN examples) |  |  |

## Write-up sentence (reusable)

> Iteration was researcher-in-the-loop: each cycle consisted of a full agent run, offline labelling against a fixed question, metric computation (`eval_run_results`), and a single targeted configuration or prompt change. Labels were used for evaluation, not for automatic prompt rewriting.
