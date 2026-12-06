"""Unit tests for eval metric helpers and screening eval."""

from evals.metrics import confusion_counts, duplicate_rate, f1_score, precision, recall
from evals.run_eval import evaluate_screening, load_gold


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


def test_evaluate_screening_fixture() -> None:
    gold = load_gold()
    metrics = evaluate_screening(gold)
    assert 0.0 <= metrics["precision"] <= 1.0
    assert 0.0 <= metrics["recall"] <= 1.0
    assert metrics["counts"].tp + metrics["counts"].fn == sum(
        1 for i in gold["items"] if i["relevant"]
    )
