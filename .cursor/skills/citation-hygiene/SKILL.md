---
name: citation-hygiene
description: Verify and normalize bibliography entries with Crossref. Use before finalizing References or when checking citation integrity.
---

# Citation hygiene (Crossref)

1. For each bibliography candidate, call **Crossref**
2. On match: normalize metadata; set `verification_status=verified`
3. On miss/error: keep entry; set `unverified` or `failed` — never invent DOI/title/year
4. Report counts: verified / attempted / unverified
5. Draft References prefer verified entries

PoC pair: **OpenAlex** retrieves, **Crossref** verifies.
