---
name: evidence-synthesis
description: Build cross-theme synthesis from screened papers—claims, tensions, gaps. Use before drafting the narrative review.
---

# Evidence synthesis

1. Take included papers only
2. Extract claims; set `is_inference` when the agent interprets beyond the source
3. Group by themes; note tensions and gaps
4. Flag thin coverage with `[INSUFFICIENT EVIDENCE]`
5. Output `Claim` list + `ThemeMap` (see `docs/specs/03-data-model.md`)

PoC: evidence comes from OpenAlex-retrieved papers; Crossref is for citations later.
