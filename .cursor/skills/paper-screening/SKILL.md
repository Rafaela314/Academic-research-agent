---
name: paper-screening
description: Screen retrieved papers with explicit include/exclude reasons. Use after multi-source search or when building the evidence set for synthesis.
---

# Paper screening

PoC LLM screen uses a five-criterion rubric (Yes/No/Unclear) for the dyslexia +
video-games + reading question:

1. Population — children with dyslexia / dyslexia-related reading difficulties
2. Intervention — video games or game-based digital interventions
3. Outcomes — reading accuracy, fluency, speed, decoding, or comprehension
4. Evidence type — empirical findings or systematic synthesis
5. Link — direct relationship intervention → reading outcomes

Rule:

- all Yes → `relevant`
- any No → `irrelevant`
- no No, ≥1 Unclear → `needs_review`

Always keep a short reason (plus criteria summary). Prefer honesty over breadth.
Output statuses only: `relevant` | `irrelevant` | `needs_review`.
