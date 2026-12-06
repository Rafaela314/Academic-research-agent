# Implementation deviations from the original plan

Use/adapt the text below in the methods or implementation chapter.
All deviations are intentional for a bounded proof of concept aligned with
supervisor feedback (start small; OpenAlex + Crossref; no Docker-for-SQLite;
ReAct with fixed prompt and explicit stop criteria; simple evals; defer
self-evaluation / prompt rewriting).

## Paragraph for the report

The original design foresaw a Google Colab prototype driven by Hugging Face
`smolagents` (`ToolCallingAgent`) with `TransformersModel`, in-process
`transformers`/`torch` inference for Qwen3-8B (with Qwen3-4B as model
fallback), and multi-corpus retrieval from OpenAlex, ERIC and Europe PMC,
plus Crossref verification. The implemented proof of concept preserves the
same research goal—evidence-grounded narrative-review drafting with auditable
retrieval and citation checks—but narrows the runtime and corpus stack for
feasibility, reproducibility and evaluation clarity.

**Orchestration.** Instead of `smolagents`, the PoC uses a custom
ReAct-style stage orchestrator with explicit tools for search, verification,
screening, synthesis and drafting. This choice prioritises transparent control
of stopping criteria (completed / partial / failed), query-revision logging and
per-run LLM budgets—requirements that are central to the evaluation protocol
and harder to audit inside a generic tool-calling agent framework during a
short PoC. Migration to `smolagents` (or equivalent) remains future work while
keeping the same tool adapters.

**Environment.** Prototyping and demonstration run on local Python 3 / CLI
rather than Google Colab. Colab is unnecessary for the PoC deliverable once a
local reproducible entrypoint exists; a notebook workflow is deferred as
optional future packaging, not a functional dependency.

**Model serving.** Qwen3-8B is retained as the PoC LLM, served locally through
Ollama and called over HTTP, rather than loaded in-process via
`transformers` and `torch` under `smolagents.TransformersModel`. This separates
application logic (retrieval, validation, persistence, orchestration) from
model runtime concerns (quantisation, device placement, serving). The client
remains compatible with OpenAI-style chat APIs so a production inference stack
(e.g. vLLM) can replace Ollama later without redesigning the pipeline.
Qwen3-4B is not implemented as a second model fallback; when the LLM budget is
exhausted or a call fails after retries, the run stops with `llm_failure` /
`llm_budget_exhausted` (fail-hard). There is no keyword-heuristic substitute
for plan/screen/synthesize/draft—partial artefacts already logged remain
inspectable, but the cycle is not marked as a successful LLM completion.

**Libraries.** The PoC uses `httpx` for scholarly and LLM HTTP access,
`pydantic` for structured validation, and `sqlite3` for research-state
persistence, matching the original non-inference stack. In-process
`transformers`/`torch` are deferred to a possible research backend; they are
not required to demonstrate agent behaviour in the PoC.

**Scholarly APIs.** Literature retrieval in v1 is limited to OpenAlex as the
initial corpus, with Crossref retained for bibliographic verification. ERIC
and Europe PMC remain architecturally planned (source enums / adapter pattern)
but are out of PoC scope following the “start small” guidance: one retrieval
API plus verification is sufficient to exercise the full loop and evaluation
metrics before multi-source merge complexity is introduced.

**Testing and gold data.** Automated tests use `pytest`. Evaluation uses a
human-labelled gold set for screening metrics (precision, recall, F1),
duplicate rate and Crossref verification counts. The fixture begins as a small
seed of real OpenAlex records and is expanded toward ~20 labelled abstracts;
labels support offline evaluation and researcher-in-the-loop iteration, not
automatic prompt rewriting.

**Storage and outputs.** SQLite stores runs, publications, screening,
claims, drafts, verification events and eval metrics. Narrative drafts are
exported as Markdown for offline reading. JSON appears in fixtures and
internal serialisation; dedicated BibTeX export is not yet implemented and is
listed as future work (references currently appear in Markdown with Crossref
verification status).

## Compact deviation table (optional figure/table)

| Original plan | PoC implementation | Justification |
|---|---|---|
| Colab prototyping | Local Python/CLI | PoC does not require Colab; notebook packaging deferred |
| `smolagents` ToolCallingAgent | Custom stage-based ReAct orchestrator | Stronger audit of stops, budgets, query revisions |
| `TransformersModel` + torch/transformers | Ollama + HTTP (`qwen3:8b`) | Lighter PoC; serving separated from app logic |
| Qwen3-4B model fallback | Heuristic/template fallback on LLM failure/budget | Preserves partial artefacts without dual-model ops |
| OpenAlex + ERIC + Europe PMC | OpenAlex (+ Crossref verify) | Start-small scope; multi-source later |
| BibTeX offline export | Markdown refs + SQLite (+ JSON fixtures) | Core loop first; BibTeX export deferred |
| Gold set ready at scale | Seed real labels → expand to ~20 | Honest incremental eval build |

## One-sentence supervisor-aligned closer

Overall, deviations replace framework and multi-API breadth with a smaller,
fully instrumented loop that still demonstrates multi-step research
automation, citation verification, explicit termination, and simple
quantitative evaluation—consistent with a proof of concept rather than a
production multi-corpus platform.
