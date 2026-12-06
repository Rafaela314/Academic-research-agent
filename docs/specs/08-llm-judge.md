# Spec 08 — LLM-as-a-judge (low-cost, distinct model)

Offline draft-quality evaluator. Complements human gold screening metrics.
Does **not** replace labelled abstracts for precision/recall.

## Models
| Role | Default | Notes |
|---|---|---|
| Generator (agent) | `qwen3:8b` via Ollama | Writing / screening assist |
| Judge (eval only) | `llama3.2:3b` via Ollama | Different model family; $0 local |

Never use the generator model as judge in the PoC (self-preference bias).

## When it runs
- After a research run produces a Markdown draft
- Separate CLI: `python -m evals.llm_judge --run-id ...` or `--draft path`
- Exactly **one** judge call per evaluation (budget-friendly)

## Rubric (scores 1–5)
- faithfulness
- coverage
- honesty
- structure

Output: JSON only + short rationale per criterion. Persist to `eval_run_results`
(`metric_name` = `judge_faithfulness`, etc., plus optional `judge_mean`).

## Non-goals
- Judge inside the ReAct loop
- Paid cloud judge APIs
- Same-model / same-family judge as generator
