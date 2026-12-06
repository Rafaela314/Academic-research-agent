"""Run PoC eval against gold fixtures and persist metrics to SQLite."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from academic_research_agent.config import get_settings
from academic_research_agent.models import (
    EvalGoldItem,
    EvalRun,
    EvalRunResult,
    Publication,
    ScreeningStatus,
    SourceApi,
)
from academic_research_agent.pipelines.iteration_log import update_cycle_eval_metrics
from academic_research_agent.pipelines.screen import classify_publication
from academic_research_agent.store import SQLiteStore
from evals.metrics import (
    confusion_counts,
    duplicate_rate,
    f1_score,
    precision,
    recall,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "gold_abstracts.json"


def _norm_title(title: str) -> str:
    return " ".join(title.lower().split())


def _item_key(doi: str | None, title: str) -> str:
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


def evaluate_screening(gold: dict) -> dict:
    question = gold["eval_question"]
    gold_relevant: set[str] = set()
    predicted_relevant: set[str] = set()
    universe: set[str] = set()
    titles: list[str] = []

    for item in gold["items"]:
        key = _item_key(item.get("doi"), item["title"])
        universe.add(key)
        titles.append(_norm_title(item["title"]))
        if item.get("relevant"):
            gold_relevant.add(key)
        pub = Publication(
            doi=item.get("doi"),
            title=item["title"],
            abstract=item.get("abstract"),
            source_api=SourceApi.OPENALEX,
        )
        status, _ = classify_publication(question, pub)
        if status == ScreeningStatus.RELEVANT:
            predicted_relevant.add(key)

    counts = confusion_counts(
        gold_relevant=gold_relevant,
        predicted_relevant=predicted_relevant,
        universe=universe,
    )
    unique_titles = len(set(titles))
    return {
        "counts": counts,
        "precision": precision(counts),
        "recall": recall(counts),
        "f1": f1_score(counts),
        "duplicate_rate": duplicate_rate(total=len(titles), unique=unique_titles),
    }


def persist_results(
    store: SQLiteStore,
    gold: dict,
    metrics: dict,
) -> str:
    eval_run = store.save_eval_run(
        EvalRun(name="screening-gold", notes=gold.get("notes"))
    )
    assert eval_run.id is not None
    for item in gold_items_from_fixture(gold):
        store.save_eval_gold_item(item)
    details = {
        "tp": metrics["counts"].tp,
        "fp": metrics["counts"].fp,
        "fn": metrics["counts"].fn,
        "tn": metrics["counts"].tn,
    }
    for name in ("precision", "recall", "f1", "duplicate_rate"):
        store.save_eval_run_result(
            EvalRunResult(
                eval_run_id=eval_run.id,
                metric_name=name,
                metric_value=float(metrics[name]),
                details=details,
            )
        )
    return eval_run.id


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PoC screening eval")
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Update this run's cycle row in iteration-log (default: latest)",
    )
    parser.add_argument("--cycle", type=int, default=None, help="Cycle number to update")
    parser.add_argument(
        "--no-iteration-log",
        action="store_true",
        help="Do not write metrics into docs/iteration-log.md",
    )
    args = parser.parse_args()
    gold = load_gold(args.fixture)
    metrics = evaluate_screening(gold)
    settings = get_settings()
    with SQLiteStore(settings.sqlite_path) as store:
        eval_id = persist_results(store, gold, metrics)
        saved = store.list_eval_metrics(eval_id)
    print(f"eval_run_id: {eval_id}")
    for row in saved:
        print(f"{row.metric_name}: {row.metric_value:.4f}")

    if not args.no_iteration_log:
        cycle = update_cycle_eval_metrics(
            gold_n=len(gold.get("items") or []),
            precision=float(metrics["precision"]),
            recall=float(metrics["recall"]),
            f1=float(metrics["f1"]),
            duplicate_rate=float(metrics["duplicate_rate"]),
            run_id=args.run_id,
            cycle=args.cycle,
            log_path=Path(settings.iteration_log_path),
        )
        if cycle is None:
            print("iteration-log: no matching cycle row found")
        else:
            print(f"iteration-log: updated cycle {cycle} eval columns")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
