"""ReAct-style orchestrator for the PoC pipeline."""

from __future__ import annotations

from pathlib import Path

from academic_research_agent.config import Settings, get_settings
from academic_research_agent.models import RunEvent, RunStatus
from academic_research_agent.pipelines.clarify import clarify_question
from academic_research_agent.pipelines.draft import build_draft
from academic_research_agent.pipelines.draft_llm import build_draft_llm
from academic_research_agent.pipelines.llm_budget import LlmBudget
from academic_research_agent.pipelines.prisma_counts import (
    compute_prisma_counts,
    log_prisma_counts,
)
from academic_research_agent.pipelines.retrieve import retrieve_with_adaptation
from academic_research_agent.pipelines.screen import screen_publications
from academic_research_agent.pipelines.screen_llm import screen_publications_llm
from academic_research_agent.pipelines.synthesize import synthesize_evidence
from academic_research_agent.pipelines.synthesize_llm import synthesize_evidence_llm
from academic_research_agent.pipelines.verify import verify_publications
from academic_research_agent.store import SQLiteStore

PROMPT_PATH = Path(__file__).parent / "prompts" / "system_react.txt"
DEFAULT_MIN_RESULTS = 1


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _decide_termination(
    *,
    has_publications: bool,
    revisions_used: int,
    max_query_revisions: int,
    relevant_count: int,
    needs_review_count: int,
    draft_saved: bool,
    llm_budget_hit: bool,
) -> tuple[RunStatus, str, str]:
    """Return status, stop_reason, outcome bucket (completed|partial|failed)."""
    if not has_publications:
        if revisions_used >= max_query_revisions:
            return RunStatus.PARTIAL, "max_query_revisions", "partial"
        return RunStatus.FAILED, "openalex_failure", "failed"

    if llm_budget_hit and not draft_saved:
        return RunStatus.PARTIAL, "llm_budget_exhausted", "partial"

    if needs_review_count > 0 and relevant_count == 0:
        return RunStatus.PARTIAL, "awaiting_human_review", "partial"

    if relevant_count == 0:
        return RunStatus.PARTIAL, "insufficient_evidence", "partial"

    if draft_saved:
        if llm_budget_hit:
            return RunStatus.PARTIAL, "llm_budget_exhausted", "partial"
        return RunStatus.COMPLETED, "draft_completed", "completed"

    return RunStatus.PARTIAL, "insufficient_evidence", "partial"


def run(question: str, settings: Settings | None = None) -> str:
    """Run clarify → retrieve → screen → synthesize → draft; persist stop_reason."""
    cfg = settings or get_settings()
    q = question.strip()
    if not q:
        return "error: empty research question"

    _ = load_system_prompt()
    store = SQLiteStore(cfg.sqlite_path)
    try:
        research_run = clarify_question(q)
        research_run.status = RunStatus.RUNNING
        research_run.max_steps = cfg.max_steps
        research_run.model_name = cfg.llm_model if cfg.llm_enabled else None
        research_run = store.save_research_run(research_run)
        assert research_run.id is not None
        run_id = research_run.id

        def _progress(msg: str) -> None:
            print(f"[run {run_id[:8]}] {msg}", flush=True)

        _progress(f"started — question={q!r}")
        prompt_log_dir = Path("data/processed/prompts") / run_id
        budget = LlmBudget(
            max_calls=cfg.llm_max_calls_per_run,
            max_input_tokens=cfg.llm_max_input_tokens,
            max_output_tokens=cfg.llm_max_output_tokens,
            max_cost_usd=cfg.llm_max_cost_usd,
            prompt_log_dir=prompt_log_dir,
        )

        _progress("retrieve: OpenAlex search…")
        retrieval = retrieve_with_adaptation(
            store=store,
            run_id=run_id,
            question=q,
            mailto=cfg.openalex_mailto,
            max_query_revisions=cfg.max_query_revisions,
            min_results=DEFAULT_MIN_RESULTS,
        )
        identified = len(retrieval.publications)
        after_dedupe = len({(p.doi or p.title.lower()) for p in retrieval.publications})
        _progress(
            f"retrieve done — pubs={identified}, "
            f"query_revisions={retrieval.revisions_used}"
        )

        _progress("verify: Crossref…")
        verifications = verify_publications(
            store=store,
            publications=retrieval.publications,
            mailto=cfg.crossref_mailto,
        )
        _progress(f"verify done — events={len(verifications)}")

        if cfg.llm_enabled:
            _progress("screen: LLM… (can take a few minutes)")
            screening = screen_publications_llm(
                store=store,
                run_id=run_id,
                question=q,
                publications=retrieval.publications,
                settings=cfg,
                budget=budget,
                pico=research_run.pico,
            )
            _progress(f"screen done — rows={len(screening)}")
            _progress("synthesize: LLM…")
            claims, theme_map = synthesize_evidence_llm(
                store=store,
                run_id=run_id,
                question=q,
                publications=retrieval.publications,
                screening=screening,
                settings=cfg,
                budget=budget,
            )
            _progress(f"synthesize done — claims={len(claims)}")
        else:
            _progress("screen: heuristic…")
            screening = screen_publications(
                store=store,
                run_id=run_id,
                question=q,
                publications=retrieval.publications,
                pico=research_run.pico,
            )
            claims, theme_map = synthesize_evidence(
                store=store,
                run_id=run_id,
                question=q,
                publications=retrieval.publications,
                screening=screening,
            )

        counts = compute_prisma_counts(
            identified=identified,
            after_dedupe=after_dedupe,
            screening=screening,
            claims_count=len(claims),
            verifications=verifications,
        )
        log_prisma_counts(store=store, run_id=run_id, counts=counts)

        relevant_count = counts["relevant"]
        needs_review_count = counts["needs_review"]
        llm_budget_hit = (
            cfg.llm_enabled and budget.calls >= cfg.llm_max_calls_per_run
        )
        _progress(
            f"prisma — relevant={relevant_count}, "
            f"needs_review={needs_review_count}, irrelevant={counts['irrelevant']}"
        )

        _, _, outcome = _decide_termination(
            has_publications=bool(retrieval.publications),
            revisions_used=retrieval.revisions_used,
            max_query_revisions=cfg.max_query_revisions,
            relevant_count=relevant_count,
            needs_review_count=needs_review_count,
            draft_saved=False,
            llm_budget_hit=False,
        )

        draft = None
        if retrieval.publications:
            if cfg.llm_enabled:
                _progress("draft: LLM… (often the slowest step)")
                draft = build_draft_llm(
                    store=store,
                    run_id=run_id,
                    question=q,
                    publications=retrieval.publications,
                    claims=claims,
                    theme_map=theme_map,
                    stop_outcome=outcome,
                    settings=cfg,
                    budget=budget,
                    pico=research_run.pico,
                    prisma_counts=counts,
                )
            else:
                draft = build_draft(
                    store=store,
                    run_id=run_id,
                    question=q,
                    publications=retrieval.publications,
                    claims=claims,
                    theme_map=theme_map,
                    stop_outcome=outcome,
                    pico=research_run.pico,
                    prisma_counts=counts,
                )
                _progress(
                    "draft done"
                    + (
                        f" — path={draft.markdown_path}"
                        if draft and draft.markdown_path
                        else ""
                    )
                )

        llm_budget_hit = (
            cfg.llm_enabled and budget.calls >= cfg.llm_max_calls_per_run
        )
        status, stop_reason, outcome = _decide_termination(
            has_publications=bool(retrieval.publications),
            revisions_used=retrieval.revisions_used,
            max_query_revisions=cfg.max_query_revisions,
            relevant_count=relevant_count,
            needs_review_count=needs_review_count,
            draft_saved=draft is not None and relevant_count > 0,
            llm_budget_hit=llm_budget_hit and budget.calls > 0,
        )

        # If LLM was enabled but every stage fell back without successful paid-quality
        # completion markers, still allow completed when draft+relevant exist and
        # budget was not the blocker.
        if (
            draft is not None
            and relevant_count > 0
            and not llm_budget_hit
        ):
            status, stop_reason, outcome = (
                RunStatus.COMPLETED,
                "draft_completed",
                "completed",
            )

        research_run.status = status
        research_run.stop_reason = stop_reason
        store.save_research_run(research_run)

        if cfg.llm_enabled:
            if budget.calls == 0:
                _progress(
                    "WARNING: LLM enabled but 0 calls succeeded — "
                    "stages used heuristic fallback (see llm_fallback_* events)"
                )
            store.save_run_event(
                RunEvent(
                    run_id=run_id,
                    step="llm_usage",
                    message=f"calls={budget.calls}",
                    payload={
                        "model": cfg.llm_model,
                        "calls": budget.calls,
                        "input_tokens": budget.input_tokens,
                        "output_tokens": budget.output_tokens,
                        "cost_usd": budget.cost_usd,
                        "events": budget.events,
                        "llm_used": budget.calls > 0,
                    },
                )
            )

        store.save_run_event(
            RunEvent(
                run_id=run_id,
                step="stop",
                message=f"stop_reason={stop_reason}",
                payload={
                    "outcome": outcome,
                    "prisma_counts": counts,
                    "publications": len(retrieval.publications),
                    "relevant": relevant_count,
                    "needs_review": needs_review_count,
                    "revisions": retrieval.revisions_used,
                    "verifications": len(verifications),
                    "llm_calls": budget.calls,
                    "draft_path": draft.markdown_path if draft else None,
                },
            )
        )

        return (
            f"run_id: {run_id}\n"
            f"status: {status.value}\n"
            f"stop_reason: {stop_reason}\n"
            f"outcome: {outcome}\n"
            f"publications: {len(retrieval.publications)}\n"
            f"relevant: {relevant_count}\n"
            f"needs_review: {needs_review_count}\n"
            f"query_revisions: {retrieval.revisions_used}\n"
            f"verifications: {len(verifications)}\n"
            f"llm_calls: {budget.calls}\n"
            f"llm_tokens_in: {budget.input_tokens}\n"
            f"llm_tokens_out: {budget.output_tokens}\n"
            f"prompt_logs: {prompt_log_dir}\n"
            f"draft: {draft.markdown_path if draft else 'none'}\n"
            f"stack: OpenAlex + Crossref + {cfg.llm_model if cfg.llm_enabled else 'no-llm'}"
        )
    finally:
        store.close()
