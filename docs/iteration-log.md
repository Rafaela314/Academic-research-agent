# Researcher-in-the-loop iteration log

Fixed eval question (keep constant across cycles when comparing eval metrics):

> Can video games improve reading skills in children with dyslexia?

Aligned with `evals/fixtures/gold_abstracts.json`. Do not invent papers or metrics.

**Soft coverage goal:** ≥ `MIN_PUBS_PER_THEME` **OpenAlex hits** and ≥ that many **relevant** pubs per query-plan theme (default 2). Thin themes warn in the CLI; they do not fail the run.

## Cycle summary table

Rows are **auto-filled** at the end of each agent run (date, run id, stop reason, counts, tokens, Crossref).
Eval columns are filled by `python -m evals.run_eval` (latest cycle by default; use `--run-id` / `--cycle`).
Judge mean is filled by `python -m evals.llm_judge --run-id <RUN_ID>`.

| Cycle | Date | Run ID | Stop reason | Pubs | Relevant | Needs review | LLM calls | Tokens in/out | Gold n | Precision | Recall | F1 | Dup rate | Crossref verified/attempted | Judge mean (llama3.2:3b) | What changed this cycle | Observation / next lever |
|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | 2026-12-06 | 54cb6920 | draft_completed | 20 | 4 | 2 | 6 | 4313/3621 | 20 | 0.85 | 1.00 | 0.92 | 0.00 | 17/20 |  | Baseline run (no change); gold realigned to dyslexia/games | Heuristic screen eval vs new gold; expand gold toward ~20 |
| 2 | 2026-12-06 | 3a6f5f0a | draft_completed | 20 | 11 | 0 | 6 | 6370/4638 | 20 | 0.85 | 1.00 | 0.92 | 0.00 | 17/20 |  | language allowlist en\|es; plan still produced Spanish theme | more relevant (11) but likely looser screen |
| 3 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | screen rubric 5-criteria (Yes/No/Unclear) |  |
| 4 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |

## How to complete eval columns

1. Update gold labels in `evals/fixtures/gold_abstracts.json` if needed (real papers only).
2. `python -m evals.run_eval` — writes Gold n / Precision / Recall / F1 / Dup rate into the log (latest cycle; or `--cycle 1` / `--run-id …`).
3. `python -m evals.llm_judge --run-id <RUN_ID>` — writes Judge mean into that run’s row.
4. Edit **What changed this cycle** / **Observation** (one lever only).

## Artifacts per run

- Draft: `data/processed/<run_id>.md`
- References export: `data/processed/refs_<run_id>.md` (Relevant + All)
- Prompt audit: `data/processed/prompts/<run_id>/`
- SQLite: `data/academic_research_agent.sqlite`

## Optional qualitative checklist (per cycle)

| Check | Pass? | Note |
|---|---|---|
| Required draft sections present |  |  |
| PICO-lite scope sensible |  |  |
| No fabricated references |  |  |
| UNVERIFIED used when Crossref misses |  |  |
| Limitations / [INSUFFICIENT EVIDENCE] honest |  |  |
| Screening disagreements noted (FP/FN examples) |  |  |
| Theme coverage ≥2 hits/theme (or justified thin themes) |  |  |

## Write-up sentence (reusable)

> Iteration was researcher-in-the-loop: each cycle consisted of a full agent run, offline labelling against a fixed question, metric computation (`eval_run_results`), and a single targeted configuration or prompt change. Labels were used for evaluation, not for automatic prompt rewriting.

## Auto-recorded runs

### Cycle 1 — `54cb6920-3e05-4ca9-83ab-54b11548becc` (2026-12-06)

- Question: Can video games improve reading skills in children with dyslexia?
- Stop: `draft_completed` · pubs=20 · relevant=4 · needs_review=2
- LLM: calls=6 · tokens=4313/3621
- Crossref: 17/20
- Theme hits: Intervention:hits=5,relevant=0; Population:hits=5,relevant=0; Outcomes:hits=5,relevant=0; Mechanisms:hits=5,relevant=0; Reviews:hits=5,relevant=0
- Coverage check: theme coverage OK (≥2/theme)
- Draft: `data/processed/54cb6920-3e05-4ca9-83ab-54b11548becc.md`
- Refs export: `data/processed/refs_54cb6920-3e05-4ca9-83ab-54b11548becc.md`
- Eval/judge columns: fill after `python -m evals.run_eval` / `python -m evals.llm_judge --run-id 54cb6920-3e05-4ca9-83ab-54b11548becc`

### Cycle 2 — `3a6f5f0a-19aa-4928-88ea-ab6c7cddb6fa` (2026-12-06)

- Question: Can video games improve reading skills in children with dyslexia?
- Stop: `draft_completed` · pubs=20 · relevant=11 · needs_review=0
- LLM: calls=6 · tokens=6370/4638
- Crossref: 17/20
- Theme hits: Video Games and Dyslexia:hits=5,relevant=5; Reading Outcomes in Dyslexia:hits=5,relevant=0; Mechanisms of Video Games:hits=5,relevant=1; Spanish Video Games and Dyslexia:hits=5,relevant=5
- Coverage check: thin themes (<2): Reading Outcomes in Dyslexia:relevant=0, Mechanisms of Video Games:relevant=1
- Draft: `data/processed/3a6f5f0a-19aa-4928-88ea-ab6c7cddb6fa.md`
- Refs export: `data/processed/refs_3a6f5f0a-19aa-4928-88ea-ab6c7cddb6fa.md`
- Eval/judge columns: fill after `python -m evals.run_eval` / `python -m evals.llm_judge --run-id 3a6f5f0a-19aa-4928-88ea-ab6c7cddb6fa`

