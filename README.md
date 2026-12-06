# Academic Research Agent

Local-first Python proof of concept: broad research question → narrative review draft.

## PoC scope (v1)
- **OpenAlex** — literature retrieval (initial scope)
- **Crossref** — bibliographic verification
- **SQLite** — local file store (no Docker)
- **ReAct** loop with limits, retries, human review, fixed prompt, clear stop criteria
- Query adaptation when results are poor; stop reason logged
- **Runtime:** local Python/CLI (Google Colab is future work, not required)

Other sources (e.g. ERIC, Europe PMC), self-evaluation, prompt rewriting, and Colab are future work.
See `docs/decisions/001-poc-scope.md`.

## Setup
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

## Run
```bash
python -m academic_research_agent "Your research question"
```
*(CLI lands in a later phase; package layout is under `src/`.)*

## Docs
- `AGENTS.md` — operating contract
- `docs/specs/` — product, architecture, data model, evals
- `docs/decisions/` — scope decisions

## Language
All repository content is English.
