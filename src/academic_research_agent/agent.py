"""ReAct-style orchestrator for the PoC pipeline."""

from __future__ import annotations

from pathlib import Path

from academic_research_agent.config import Settings, get_settings
from academic_research_agent.models import RunEvent, RunStatus
from academic_research_agent.pipelines.clarify import clarify_question
from academic_research_agent.pipelines.draft import build_draft
from academic_research_agent.pipelines.draft_llm import build_draft_llm
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.pipelines.prisma_counts import (
    compute_prisma_counts,
    log_prisma_counts,
)
from academic_research_agent.pipelines.iteration_log import (
    export_reference_lists,
    record_run_in_iteration_log,
    relevant_counts_by_theme,
    theme_coverage_report,
)
from academic_research_agent.pipelines.query_plan_llm import build_query_plan_llm
from academic_research_agent.pipelines.retrieve import (
    retrieve_multi_theme,
    retrieve_with_adaptation,
)
from academic_research_agent.pipelines.screen import screen_publications
from academic_research_agent.pipelines.screen_llm import screen_publications_llm
from academic_research_agent.pipelines.synthesize import synthesize_evidence
from academic_research_agent.pipelines.synthesize_llm import synthesize_evidence_llm
from academic_research_agent.pipelines.verify import verify_publications
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import LlmFailure

PROMPT_PATH = Path(__file__).parent / "prompts" / "system_react.txt"
DEFAULT_MIN_RESULTS = 1
PER_THEME_LIMIT = 5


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
    llm_failure: bool = False,
) -> tuple[RunStatus, str, str]:
    """Return status, stop_reason, outcome bucket (completed|partial|failed)."""
    if llm_failure:
        if has_publications:
            return RunStatus.PARTIAL, "llm_failure", "partial"
        return RunStatus.FAILED, "llm_failure", "failed"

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
    """Run clarify → plan → retrieve → screen → synthesize → draft."""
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

        screening = []
        claims = []
        theme_map = None
        draft = None
        verifications: list = []
        counts: dict[str, int] = {}
        relevant_count = 0
        needs_review_count = 0
        retrieval = None
        llm_failed = False
        llm_error_msg = ""

        try:
            if cfg.llm_enabled:
                _progress("query_plan: LLM multi-theme plan…")
                themes = build_query_plan_llm(
                    store=store,
                    run_id=run_id,
                    question=q,
                    settings=cfg,
                    budget=budget,
                    pico=research_run.pico,
                )
                research_run.themes = [t.name for t in themes]
                store.save_research_run(research_run)
                _progress(
                    "query_plan done — "
                    + ", ".join(f"{t.name!r}" for t in themes)
                )
                _progress("retrieve: OpenAlex multi-theme…")
                retrieval = retrieve_multi_theme(
                    store=store,
                    run_id=run_id,
                    themes=themes,
                    mailto=cfg.openalex_mailto,
                    per_theme_limit=PER_THEME_LIMIT,
                    languages=cfg.openalex_language_list(),
                )
                if len(retrieval.publications) > cfg.llm_max_publications:
                    retrieval.publications = retrieval.publications[
                        : cfg.llm_max_publications
                    ]
                    _progress(
                        f"retrieve capped to {cfg.llm_max_publications} "
                        "pubs for LLM budget"
                    )
            else:
                _progress("retrieve: OpenAlex single-query…")
                retrieval = retrieve_with_adaptation(
                    store=store,
                    run_id=run_id,
                    question=q,
                    mailto=cfg.openalex_mailto,
                    max_query_revisions=cfg.max_query_revisions,
                    min_results=DEFAULT_MIN_RESULTS,
                    languages=cfg.openalex_language_list(),
                )

            identified = len(retrieval.publications)
            after_dedupe = identified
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
            _progress(
                f"prisma — relevant={relevant_count}, "
                f"needs_review={needs_review_count}, "
                f"irrelevant={counts['irrelevant']}"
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

            if retrieval.publications and theme_map is not None:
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

        except (LlmFailure, BudgetExhausted) as exc:
            llm_failed = True
            llm_error_msg = str(exc)
            _progress(f"LLM HARD FAIL: {exc}")
            if retrieval is None:
                from academic_research_agent.pipelines.retrieve import RetrievalResult

                retrieval = RetrievalResult()
            if not counts and retrieval.publications and screening:
                identified = len(retrieval.publications)
                counts = compute_prisma_counts(
                    identified=identified,
                    after_dedupe=identified,
                    screening=screening,
                    claims_count=len(claims),
                    verifications=verifications,
                )
                relevant_count = counts.get("relevant", 0)
                needs_review_count = counts.get("needs_review", 0)
            elif not counts:
                counts = {
                    "identified_openalex": len(retrieval.publications),
                    "after_dedupe": len(retrieval.publications),
                    "screened": 0,
                    "relevant": 0,
                    "irrelevant": 0,
                    "needs_review": 0,
                    "included_in_synthesis": 0,
                    "crossref_verified": 0,
                    "crossref_unverified": 0,
                }

        llm_budget_hit = (
            cfg.llm_enabled and budget.calls >= cfg.llm_max_calls_per_run
        )
        status, stop_reason, outcome = _decide_termination(
            has_publications=bool(retrieval and retrieval.publications),
            revisions_used=retrieval.revisions_used if retrieval else 0,
            max_query_revisions=cfg.max_query_revisions,
            relevant_count=relevant_count,
            needs_review_count=needs_review_count,
            draft_saved=draft is not None and relevant_count > 0,
            llm_budget_hit=llm_budget_hit and budget.calls > 0,
            llm_failure=llm_failed,
        )

        if (
            not llm_failed
            and draft is not None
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
                        "llm_failure": llm_failed,
                        "llm_error": llm_error_msg or None,
                    },
                )
            )

        theme_queries = retrieval.theme_queries if retrieval else []
        rel_by_theme = (
            relevant_counts_by_theme(retrieval.publications, screening)
            if retrieval and screening
            else {}
        )
        # Always evaluate relevant quota for planned themes (0 if none tagged).
        for t in theme_queries:
            rel_by_theme.setdefault(str(t.get("name") or "?"), 0)
        _, thin_themes = theme_coverage_report(
            theme_queries,
            min_pubs_per_theme=cfg.min_pubs_per_theme,
            relevant_by_theme=rel_by_theme,
        )
        if thin_themes:
            _progress(
                f"WARNING: theme coverage below "
                f"{cfg.min_pubs_per_theme}/theme → {', '.join(thin_themes)}"
            )

        refs_path = None
        if retrieval and retrieval.publications:
            refs_path = export_reference_lists(
                run_id=run_id,
                publications=retrieval.publications,
                screening=screening,
            )
            _progress(f"refs export — {refs_path}")

        verified = int(counts.get("crossref_verified", 0)) if counts else 0
        unverified = int(counts.get("crossref_unverified", 0)) if counts else 0
        log_path, cycle_n, _ = record_run_in_iteration_log(
            run_id=run_id,
            question=q,
            stop_reason=stop_reason,
            pubs=len(retrieval.publications) if retrieval else 0,
            relevant=relevant_count,
            needs_review=needs_review_count,
            llm_calls=budget.calls,
            tokens_in=budget.input_tokens,
            tokens_out=budget.output_tokens,
            crossref_verified=verified,
            crossref_attempted=verified + unverified,
            theme_queries=theme_queries,
            draft_path=draft.markdown_path if draft else None,
            refs_path=str(refs_path) if refs_path else None,
            min_pubs_per_theme=cfg.min_pubs_per_theme,
            relevant_by_theme=rel_by_theme,
            log_path=Path(cfg.iteration_log_path),
        )
        _progress(f"iteration-log updated — cycle {cycle_n} → {log_path}")

        store.save_run_event(
            RunEvent(
                run_id=run_id,
                step="stop",
                message=f"stop_reason={stop_reason}",
                payload={
                    "outcome": outcome,
                    "prisma_counts": counts,
                    "publications": len(retrieval.publications) if retrieval else 0,
                    "relevant": relevant_count,
                    "needs_review": needs_review_count,
                    "revisions": retrieval.revisions_used if retrieval else 0,
                    "verifications": len(verifications),
                    "llm_calls": budget.calls,
                    "draft_path": draft.markdown_path if draft else None,
                    "theme_queries": theme_queries,
                    "llm_failure": llm_failed,
                    "refs_path": str(refs_path) if refs_path else None,
                    "thin_themes": thin_themes,
                    "iteration_cycle": cycle_n,
                },
            )
        )

        return (
            f"run_id: {run_id}\n"
            f"status: {status.value}\n"
            f"stop_reason: {stop_reason}\n"
            f"outcome: {outcome}\n"
            f"publications: {len(retrieval.publications) if retrieval else 0}\n"
            f"relevant: {relevant_count}\n"
            f"needs_review: {needs_review_count}\n"
            f"query_revisions: {retrieval.revisions_used if retrieval else 0}\n"
            f"themes: {len(theme_queries)}\n"
            f"thin_themes: {', '.join(thin_themes) if thin_themes else 'none'}\n"
            f"verifications: {len(verifications)}\n"
            f"llm_calls: {budget.calls}\n"
            f"llm_tokens_in: {budget.input_tokens}\n"
            f"llm_tokens_out: {budget.output_tokens}\n"
            f"prompt_logs: {prompt_log_dir}\n"
            f"draft: {draft.markdown_path if draft else 'none'}\n"
            f"refs: {refs_path or 'none'}\n"
            f"iteration_log: {log_path} (cycle {cycle_n})\n"
            f"llm_error: {llm_error_msg or 'none'}\n"
            f"stack: OpenAlex + Crossref + {cfg.llm_model if cfg.llm_enabled else 'no-llm'}"
        )
    finally:
        store.close()
