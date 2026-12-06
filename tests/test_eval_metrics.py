"""Unit tests for eval metric helpers and screening eval."""

from academic_research_agent.models import (
    Publication,
    RunPublication,
    ScreeningStatus,
    SourceApi,
)
from evals.metrics import (
    confusion_counts,
    duplicate_rate,
    f1_score,
    precision,
    recall,
    retrieval_hit_rate,
)
from evals.run_eval import evaluate_run_overlap, load_gold


def test_confusion_and_scores() -> None:
    counts = confusion_counts(
        gold_relevant={"a", "b"},
        predicted_relevant={"a", "c"},
        universe={"a", "b", "c", "d"},
    )
    assert counts.tp == 1
    assert counts.fp == 1
    assert counts.fn == 1
    assert counts.tn == 1
    assert precision(counts) == 0.5
    assert recall(counts) == 0.5
    assert f1_score(counts) == 0.5


def test_duplicate_rate() -> None:
    assert duplicate_rate(total=4, unique=3) == 0.25
    assert duplicate_rate(total=0, unique=0) == 0.0


def test_retrieval_hit_rate() -> None:
    assert (
        retrieval_hit_rate(
            gold_relevant={"a", "b", "c"},
            retrieved={"b", "x"},
        )
        == 1 / 3
    )
    assert retrieval_hit_rate(gold_relevant=set(), retrieved={"a"}) == 0.0


def test_gold_fixture_loads() -> None:
    gold = load_gold()
    assert gold["eval_question"]
    assert len(gold["items"]) >= 10
    assert sum(1 for i in gold["items"] if i["relevant"]) >= 1


def test_evaluate_run_overlap_scores_agent_decisions() -> None:
    gold = {
        "eval_question": "q",
        "items": [
            {"doi": "10.1/a", "title": "Relevant Hit", "relevant": True},
            {"doi": "10.1/b", "title": "Irrelevant Hit", "relevant": False},
            {"doi": "10.1/c", "title": "Missed Relevant", "relevant": True},
        ],
    }
    pubs = [
        Publication(
            id="p1",
            doi="10.1/a",
            title="Relevant Hit",
            source_api=SourceApi.OPENALEX,
        ),
        Publication(
            id="p2",
            doi="10.1/b",
            title="Irrelevant Hit",
            source_api=SourceApi.OPENALEX,
        ),
    ]
    screening = [
        RunPublication(
            run_id="r",
            publication_id="p1",
            screening_status=ScreeningStatus.RELEVANT,
        ),
        RunPublication(
            run_id="r",
            publication_id="p2",
            screening_status=ScreeningStatus.IRRELEVANT,
        ),
    ]
    metrics = evaluate_run_overlap(gold, publications=pubs, screening=screening)
    assert metrics["mode"] == "run_overlap"
    assert metrics["overlap_n"] == 2
    assert metrics["retrieval_hit_rate"] == 0.5
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
