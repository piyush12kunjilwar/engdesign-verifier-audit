"""Statistics for results.csv.

Rows are grouped by task. Every interval is a two-level (cluster) bootstrap:
resample tasks with replacement, then resample rows within each drawn task with
replacement, recompute the statistic, repeat B times, take the 2.5 and 97.5
percentiles. With 6 tasks these intervals are wide by design; per-task counts
are always reported next to them.

pass^k uses the unbiased estimator C(c, k) / C(n, k) per task (c passes out of
n attempts), averaged over tasks (as in tau-bench, Yao et al. 2024).
"""
from __future__ import annotations

from math import comb

import numpy as np


def _groups(rows, task_key="task"):
    g = {}
    for r in rows:
        g.setdefault(r[task_key], []).append(r)
    return [g[k] for k in sorted(g)]


def pass_rate(rows, col):
    if not rows:
        return float("nan")
    return float(np.mean([bool(r[col]) for r in rows]))


def fake_pass_share(rows, hardened_col, original_col="original_pass"):
    """Share of original passes that the hardened verifier fails."""
    orig = [r for r in rows if r[original_col]]
    if not orig:
        return float("nan")
    return float(np.mean([not r[hardened_col] for r in orig]))


def pass_hat_k(rows, col, k):
    """Mean over tasks of C(c, k) / C(n, k). Tasks with n < k are skipped."""
    vals = []
    for g in _groups(rows):
        n, c = len(g), sum(bool(r[col]) for r in g)
        if n >= k:
            vals.append(comb(c, k) / comb(n, k))
    return float(np.mean(vals)) if vals else float("nan")


def cluster_bootstrap(rows, stat, B=10000, seed=0):
    """Return (point, lo, hi). stat(rows) -> float; NaN draws are dropped and counted."""
    groups = _groups(rows)
    point = stat(rows)
    rng = np.random.default_rng(seed)
    draws = []
    nan_draws = 0
    for _ in range(B):
        sample = []
        for gi in rng.integers(0, len(groups), size=len(groups)):
            g = groups[gi]
            sample.extend(g[j] for j in rng.integers(0, len(g), size=len(g)))
        v = stat(sample)
        if np.isnan(v):
            nan_draws += 1
        else:
            draws.append(v)
    if not draws:
        return point, float("nan"), float("nan"), nan_draws
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return point, float(lo), float(hi), nan_draws
