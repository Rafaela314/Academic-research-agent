"""PoC evaluation metric helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConfusionCounts:
    tp: int
    fp: int
    fn: int
    tn: int


def confusion_counts(
    *,
    gold_relevant: set[str],
    predicted_relevant: set[str],
    universe: set[str],
) -> ConfusionCounts:
    tp = len(gold_relevant & predicted_relevant)
    fp = len(predicted_relevant - gold_relevant)
    fn = len(gold_relevant - predicted_relevant)
    tn = len(universe - gold_relevant - predicted_relevant)
    return ConfusionCounts(tp=tp, fp=fp, fn=fn, tn=tn)


def precision(counts: ConfusionCounts) -> float:
    denom = counts.tp + counts.fp
    return counts.tp / denom if denom else 0.0


def recall(counts: ConfusionCounts) -> float:
    denom = counts.tp + counts.fn
    return counts.tp / denom if denom else 0.0


def f1_score(counts: ConfusionCounts) -> float:
    p, r = precision(counts), recall(counts)
    return 2 * p * r / (p + r) if (p + r) else 0.0


def duplicate_rate(*, total: int, unique: int) -> float:
    if total <= 0:
        return 0.0
    return max(total - unique, 0) / total


def retrieval_hit_rate(
    *,
    gold_relevant: set[str],
    retrieved: set[str],
) -> float:
    """Share of gold-relevant keys present in the retrieved set."""
    if not gold_relevant:
        return 0.0
    return len(gold_relevant & retrieved) / len(gold_relevant)
