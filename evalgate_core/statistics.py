"""Paired bootstrap intervals for regression gating.

The interval is a percentile bootstrap of the mean paired drop
(baseline score minus candidate score), aligned by case id.
"""

from __future__ import annotations

import math
import random


def paired_bootstrap_delta(
    baseline: list[float],
    candidate: list[float],
    *,
    resamples: int = 1000,
    confidence: float = 0.95,
    seed: int = 0,
    clusters: list[str] | None = None,
) -> tuple[float, float, float]:
    """Return (point drop, lower CI, upper CI).

    A positive drop means the candidate scored below the baseline.
    """

    if len(baseline) != len(candidate) or not baseline:
        raise ValueError("paired bootstrap requires equal non-empty series")
    deltas = [base - current for base, current in zip(baseline, candidate, strict=True)]
    point = sum(deltas) / len(deltas)
    if len(deltas) == 1 or resamples < 1:
        return point, point, point

    rng = random.Random(seed)
    groups = _cluster_groups(deltas, clusters)
    means: list[float] = []
    keys = list(groups)
    for _ in range(resamples):
        if len(keys) == len(deltas):
            total = 0.0
            for _ in range(len(deltas)):
                total += deltas[rng.randrange(len(deltas))]
            means.append(total / len(deltas))
            continue
        chosen = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        sample = [value for key in chosen for value in groups[key]]
        means.append(sum(sample) / len(sample))
    means.sort()

    alpha = min(1.0, max(0.0, 1.0 - confidence))
    low_index = min(resamples - 1, max(0, math.floor((alpha / 2) * resamples)))
    high_index = min(resamples - 1, max(0, math.ceil((1.0 - alpha / 2) * resamples) - 1))
    return point, means[low_index], means[high_index]


def _cluster_groups(deltas: list[float], clusters: list[str] | None) -> dict[str, list[float]]:
    if not clusters or len(clusters) != len(deltas):
        return {str(index): [delta] for index, delta in enumerate(deltas)}
    groups: dict[str, list[float]] = {}
    for cluster, delta in zip(clusters, deltas, strict=True):
        groups.setdefault(cluster, []).append(delta)
    return groups
