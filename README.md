# Academic Research Agent

Local-first **LLM-powered planning agent** that turns a broad research question
into an evidence-grounded **narrative review** draft.

The LLM (default: Qwen3-8B via Ollama) plans multi-theme searches, screens
abstracts, synthesizes claims, and drafts the paper. Scholarly APIs only
**retrieve** and **verify** metadata — they never write the review.

## What the LLM does vs tools

| Step | Who | Role |
|---|---|---|
| Clarify (PICO-lite) | Deterministic helper | Light scope framing |
| **Query plan** | **LLM** | 3–5 themes + OpenAlex queries (planning) |
| Retrieve | OpenAlex | Fetch works per theme; merge + dedupe |
| Verify | Crossref | Check DOIs / metadata (`UNVERIFIED` on miss) |
| **Screen** | **LLM** | 5-criteria rubric → relevant / irrelevant / needs_review |
| **Synthesize** | **LLM** | Claims, themes, tensions, gaps |
| **Draft** | **LLM** | Full narrative review (Markdown) |
| Persist / audit | SQLite + files | Runs, events, prompt logs, iteration log |
| Offline judge (optional) | LLM (`llama3.2:3b`) | Scores draft quality; distinct from generator |

`LLM_ENABLED=false` is rejected: this PoC is LLM-only for plan / screen /
synthesize / draft (no keyword-heuristic substitute).

## PoC scope (v1)

- Stack: OpenAlex + Crossref + local LLM + SQLite (no Docker)
- Loop: ReAct-style pipeline with budgets, retries, fail-hard LLM policy, logged stop reason
- Runtime: local Python / CLI (Google Colab = future work)
- Deferred: ERIC / Europe PMC, prompt rewriting, self-eval in-loop  
  See `docs/decisions/001-poc-scope.md` and `AGENTS.md`.

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com) with models pulled, e.g.:
  ```bash
  ollama pull qwen3:8b
  ollama pull llama3.2:3b   # offline judge only
  ```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"            # or: pip install -r requirements.txt
cp .env.example .env               # set OPENALEX_MAILTO / CROSSREF_MAILTO to your email
```

## Run the agent

```bash
python -m academic_research_agent "Can video games improve reading skills in children with dyslexia?"
```

Typical console stages: `query_plan` → `retrieve` → `verify` → `screen` →
`synthesize` → `draft` → iteration-log update.

### Evidence of execution (per run)

| Artifact | Path |
|---|---|
| Draft | `data/processed/<run_id>.md` |
| Reference export | `data/processed/refs_<run_id>.md` |
| Prompt audit (LLM messages + responses) | `data/processed/prompts/<run_id>/` |
| SQLite state | `data/academic_research_agent.sqlite` |
| Researcher-in-the-loop log | `docs/iteration-log.md` |

## Evaluation

Fixed gold question (must match the iteration-log question):

> Can video games improve reading skills in children with dyslexia?

```bash
# Agent screen decisions vs gold (overlap) + retrieval hit-rate
python -m evals.run_eval --run-id <RUN_ID>

# Optional: re-screen full gold with the LLM rubric
python -m evals.run_eval --mode agent

# Offline draft judge (separate model)
python -m evals.llm_judge --run-id <RUN_ID>
```

Primary screening metric is **recall** on gold-relevant items in the run
overlap; **retrieval hit-rate** is reported separately (coverage ≠ screening).

## Tests

```bash
pytest -q
```

Unit / functional coverage includes agent loop (mocked LLM + APIs), multi-theme
retrieve, screen criteria rule, eval metrics, iteration-log updates, and LLM
retry/fail-hard behaviour.

## Project layout

```
src/academic_research_agent/   # CLI agent + pipelines + tools
evals/                         # gold fixture, run_eval, llm_judge
docs/specs/                    # architecture, LLM, eval specs
docs/iteration-log.md          # cycle metrics + levers
docs/decisions/                # PoC scope decisions
tests/                         # pytest suite
```

## Language

All repository content and agent artefacts are English.
