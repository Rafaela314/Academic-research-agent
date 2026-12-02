# Spec 02 — Architecture

## Goals
- Local-first, Colab-ready later
- PoC: OpenAlex retrieve + Crossref verify
- ReAct orchestrator with limits, retries, human review
- Pluggable source adapters (ERIC / Europe PMC later)
- SQLite file persistence (no Docker)

## Components

```text
User prompt
   │
   ▼
ReAct orchestrator (fixed prompt, stop criteria, stop-reason log)
   ├── tools: openalex, crossref  (+ eric, europe_pmc later)
   ├── models / sqlite store
   ├── prompts/ (fixed for PoC)
   └── pipeline → artifacts (plan, screening, synthesis, draft, bib, run log)
```

## Sources

| Source | PoC | Role |
|---|---|---|
| OpenAlex | yes | retrieval |
| Crossref | yes | citation verify / normalize |
| ERIC | later | education retrieval |
| Europe PMC | later | biomedical + full text signals |

## Loop behavior (PoC)
- Observe results → act (search / screen / draft / verify)
- If retrieval is poor: **revise query** (visible adaptation)
- Retries + hard limits; human review checkpoints
- On stop: write explicit **stop reason** to the run log

## Package layout
- `src/academic_research_agent/{agent,config}.py`
- `models/`, `tools/`, `pipelines/`, `prompts/`, `store/` (SQLite)

## Failure policy
- OpenAlex fail ⇒ stop before drafting
- Crossref miss ⇒ `UNVERIFIED` (never invent metadata)

## Non-goals (PoC)
Microservices, job queues, Docker-for-SQLite, multi-tenant backend
