"""Run PoC eval against gold fixtures and persist metrics to SQLite.

Modes
-----
- run: agent decisions already stored for a run, scored on DOI/title overlap
  with gold; also reports retrieval hit-rate of gold-relevant papers.
- agent: re-screen the full gold fixture with the same LLM rubric (needs Ollama).

Default: ``run`` (requires ``--run-id``). Keyword/heuristic screening is not
part of this PoC eval path.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from academic_research_agent.config import Settings, get_settings
from academic_research_agent.models import (
    EvalGoldItem,
    EvalRun,
    EvalRunResult,
    Publication,
    RunPublication,
    ScreeningStatus,
    SourceApi,
)
from academic_research_agent.pipelines.iteration_log import (
    update_cycle_eval_metrics,
    update_cycle_retrieval_hit_rate,
)
from academic_research_agent.pipelines.llm_budget import LlmBudget
from academic_research_agent.pipelines.screen_llm import predict_screening
from academic_research_agent.store import SQLiteStore
from evals.metrics import (
    confusion_counts,
    duplicate_rate,
    f1_score,
    precision,
    recall,
    retrieval_hit_rate,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "gold_abstracts.json"


def _norm_title(title: str) -> str:
    return " ".join(title.lower().split())


def item_key(doi: str | None, title: str) -> str:
    return f"doi:{doi.lower()}" if doi else f"title:{_norm_title(title)}"


def load_gold(path: Path = FIXTURE_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def gold_items_from_fixture(gold: dict) -> list[EvalGoldItem]:
    return [
        EvalGoldItem(
            doi=i.get("doi"),
            title=i["title"],
            abstract=i.get("abstract"),
            relevant=bool(i.get("relevant")),
            theme_tags=i.get("theme_tags") or [],
        )
        for i in gold["items"]
    ]


def _score_predictions(
    gold: dict,
    *,
    predicted_relevant: set[str],
    universe: set[str] | None = None,
) -> dict:
    gold_relevant: set[str] = set()
    all_keys: set[str] = set()
    titles: list[str] = []
    for item in gold["items"]:
        key = item_key(item.get("doi"), item["title"])
        all_keys.add(key)
        titles.append(_norm_title(item["title"]))
        if item.get("relevant"):
            gold_relevant.add(key)
    use_universe = universe if universe is not None else all_keys
    gold_rel = gold_relevant & use_universe
    pred_rel = predicted_relevant & use_universe
    counts = confusion_counts(
        gold_relevant=gold_rel,
        predicted_relevant=pred_rel,
        universe=use_universe,
    )
    unique_titles = len(set(titles))
    return {
        "counts": counts,
        "precision": precision(counts),
        "recall": recall(counts),
        "f1": f1_score(counts),
        "duplicate_rate": duplicate_rate(total=len(titles), unique=unique_titles),
        "universe_n": len(use_universe),
        "gold_relevant_in_universe": len(gold_rel),
    }


def evaluate_run_overlap(
    gold: dict,
    *,
    publications: list[Publication],
    screening: list[RunPublication],
) -> dict:
    """Score stored agent screen decisions on pubs that match gold by DOI/title."""
    status_by_pub_id = {s.publication_id: s.screening_status for s in screening}
    retrieved_keys: set[str] = set()
    predicted_relevant: set[str] = set()
    for pub in publications:
        if not pub.id:
            continue
        key = item_key(pub.doi, pub.title)
        retrieved_keys.add(key)
        if status_by_pub_id.get(pub.id) == ScreeningStatus.RELEVANT:
            predicted_relevant.add(key)

    gold_keys = {item_key(i.get("doi"), i["title"]) for i in gold["items"]}
    overlap = retrieved_keys & gold_keys
    metrics = _score_predictions(
        gold, predicted_relevant=predicted_relevant, universe=overlap
    )
    metrics["mode"] = "run_overlap"
    metrics["retrieved_n"] = len(retrieved_keys)
    metrics["overlap_n"] = len(overlap)

    gold_relevant = {
        item_key(i.get("doi"), i["title"])
        for i in gold["items"]
        if i.get("relevant")
    }
    hit = retrieval_hit_rate(
        gold_relevant=gold_relevant, retrieved=retrieved_keys
    )
    metrics["retrieval_hit_rate"] = hit
    metrics["gold_relevant_n"] = len(gold_relevant)
    metrics["gold_relevant_retrieved"] = len(gold_relevant & retrieved_keys)
    return metrics


def evaluate_screening_agent(
    gold: dict,
    *,
    settings: Settings,
) -> dict:
    """Re-screen the gold fixture with the LLM rubric (needs local LLM)."""
    question = gold["eval_question"]
    pubs: list[Publication] = []
    key_by_id: dict[str, str] = {}
    for i, item in enumerate(gold["items"]):
        pid = f"gold-{i}"
        key = item_key(item.get("doi"), item["title"])
        key_by_id[pid] = key
        pubs.append(
            Publication(
                id=pid,
                doi=item.get("doi"),
                title=item["title"],
                abstract=item.get("abstract"),
                source_api=SourceApi.OPENALEX,
            )
        )
    budget = LlmBudget(
        max_calls=max(settings.llm_max_calls_per_run, 20),
        max_input_tokens=settings.llm_max_input_tokens * 20,
        max_output_tokens=settings.llm_max_output_tokens * 20,
        max_cost_usd=0.0,
        prompt_log_dir=Path("data/processed/prompts") / "eval_screen",
    )
    decisions = predict_screening(
        question=question,
        publications=pubs,
        settings=settings,
        budget=budget,
        progress_label="eval-agent",
    )
    predicted = {
        key_by_id[pid]
        for pid, (status, _) in decisions.items()
        if status == ScreeningStatus.RELEVANT and pid in key_by_id
    }
    needs_review = sum(
        1
        for _, (status, _) in decisions.items()
        if status == ScreeningStatus.NEEDS_REVIEW
    )
    metrics = _score_predictions(gold, predicted_relevant=predicted)
    metrics["mode"] = "agent_gold_rescreen"
    metrics["needs_review_n"] = needs_review
    metrics["llm_calls"] = budget.calls
    return metrics


def persist_results(
    store: SQLiteStore,
    gold: dict,
    metrics: dict,
    *,
    name: str,
) -> str:
    eval_run = store.save_eval_run(
        EvalRun(name=name, notes=gold.get("notes"))
    )
    assert eval_run.id is not None
    for item in gold_items_from_fixture(gold):
        store.save_eval_gold_item(item)
    details = {
        "tp": metrics["counts"].tp,
        "fp": metrics["counts"].fp,
        "fn": metrics["counts"].fn,
        "tn": metrics["counts"].tn,
        "mode": metrics.get("mode"),
        "universe_n": metrics.get("universe_n"),
        "overlap_n": metrics.get("overlap_n"),
        "retrieval_hit_rate": metrics.get("retrieval_hit_rate"),
        "gold_relevant_retrieved": metrics.get("gold_relevant_retrieved"),
        "gold_relevant_n": metrics.get("gold_relevant_n"),
        "needs_review_n": metrics.get("needs_review_n"),
    }
    for name_m in ("precision", "recall", "f1", "duplicate_rate"):
        store.save_eval_run_result(
            EvalRunResult(
                eval_run_id=eval_run.id,
                metric_name=name_m,
                metric_value=float(metrics[name_m]),
                details=details,
            )
        )
    if "retrieval_hit_rate" in metrics:
        store.save_eval_run_result(
            EvalRunResult(
                eval_run_id=eval_run.id,
                metric_name="retrieval_hit_rate",
                metric_value=float(metrics["retrieval_hit_rate"]),
                details=details,
            )
        )
    return eval_run.id


def main() -> int:
    parser = argparse.ArgumentParser(
        description="PoC screening + retrieval eval (LLM agent decisions vs gold)"
    )
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Research run id (or 8-char prefix) for overlap + hit-rate",
    )
    parser.add_argument("--cycle", type=int, default=None, help="Cycle number to update")
    parser.add_argument(
        "--mode",
        choices=("run", "agent"),
        default="run",
        help="run=stored LLM screen on overlap (needs --run-id); "
        "agent=re-screen full gold with LLM rubric",
    )
    parser.add_argument(
        "--no-iteration-log",
        action="store_true",
        help="Do not write metrics into docs/iteration-log.md",
    )
    args = parser.parse_args()
    gold = load_gold(args.fixture)
    settings = get_settings()

    with SQLiteStore(settings.sqlite_path) as store:
        resolved_run: str | None = None

        if args.mode == "agent":
            print("mode=agent — re-screening gold with LLM rubric…", flush=True)
            metrics = evaluate_screening_agent(gold, settings=settings)
            eval_name = "screening-gold-agent"
        else:
            if not args.run_id:
                raise SystemExit(
                    "--mode run requires --run-id "
                    "(or use --mode agent to re-screen the gold fixture)"
                )
            resolved_run = store.resolve_run_id(args.run_id)
            if not resolved_run:
                raise SystemExit(f"run not found: {args.run_id}")
            pubs = store.list_publications_for_run(resolved_run)
            screening = store.list_run_publications(resolved_run)
            if not pubs:
                raise SystemExit(f"no publications linked to run {resolved_run}")
            metrics = evaluate_run_overlap(
                gold, publications=pubs, screening=screening
            )
            eval_name = "screening-run-overlap"

        eval_id = persist_results(store, gold, metrics, name=eval_name)

    print(f"eval_run_id: {eval_id}")
    print(f"mode: {metrics.get('mode')}")
    for key in (
        "precision",
        "recall",
        "f1",
        "duplicate_rate",
        "universe_n",
        "overlap_n",
        "retrieved_n",
        "gold_relevant_retrieved",
        "gold_relevant_n",
        "retrieval_hit_rate",
        "needs_review_n",
        "llm_calls",
    ):
        if key not in metrics:
            continue
        val = metrics[key]
        if isinstance(val, float):
            print(f"{key}: {val:.4f}")
        else:
            print(f"{key}: {val}")
    counts = metrics["counts"]
    print(f"confusion: tp={counts.tp} fp={counts.fp} fn={counts.fn} tn={counts.tn}")

    if not args.no_iteration_log:
        log_run = resolved_run or args.run_id
        cycle = update_cycle_eval_metrics(
            gold_n=len(gold.get("items") or []),
            precision=float(metrics["precision"]),
            recall=float(metrics["recall"]),
            f1=float(metrics["f1"]),
            duplicate_rate=float(metrics["duplicate_rate"]),
            run_id=log_run,
            cycle=args.cycle,
            log_path=Path(settings.iteration_log_path),
        )
        if cycle is None:
            print("iteration-log: no matching cycle row found")
        else:
            print(
                f"iteration-log: updated cycle {cycle} "
                f"eval columns ({metrics.get('mode')})"
            )
            if "retrieval_hit_rate" in metrics:
                update_cycle_retrieval_hit_rate(
                    hit_rate=float(metrics["retrieval_hit_rate"]),
                    retrieved=int(metrics.get("gold_relevant_retrieved") or 0),
                    gold_relevant=int(metrics.get("gold_relevant_n") or 0),
                    overlap_n=int(metrics.get("overlap_n") or 0),
                    mode=str(metrics.get("mode") or ""),
                    run_id=log_run,
                    cycle=cycle,
                    log_path=Path(settings.iteration_log_path),
                )
                print(
                    f"iteration-log: retrieval hit-rate "
                    f"{metrics['retrieval_hit_rate']:.2f} "
                    f"({metrics.get('gold_relevant_retrieved')}/"
                    f"{metrics.get('gold_relevant_n')})"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
