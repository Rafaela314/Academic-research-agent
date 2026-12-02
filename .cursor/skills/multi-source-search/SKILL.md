---
name: multi-source-search
description: Build and run literature search plans. PoC uses OpenAlex only; keep adapters ready for ERIC and Europe PMC later. Use when retrieving literature or creating queries.
---

# Literature search

## PoC (v1)
1. From clarified themes, write OpenAlex queries
2. Call **OpenAlex**
3. If results are poor: revise query (log the change)
4. Dedupe by DOI → normalized title (+ year)
5. Return `SearchPlan` + `Paper` list

Crossref is citation hygiene, not retrieval.

## Later
Add ERIC and Europe PMC via the same adapter pattern.
Do not require them in PoC runs. See `docs/decisions/001-poc-scope.md`.
