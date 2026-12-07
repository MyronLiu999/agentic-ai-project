"""Lecture 7 estimators. Rates and deltas use fractions (0.1 = ten percentage points)."""
from __future__ import annotations

import math
import statistics


def _integer(value, name, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def pass_rates(n: int, c: int, k: int) -> dict:
    _integer(n, "n")
    _integer(c, "c", 0)
    _integer(k, "k")
    if c > n or k > n:
        raise ValueError("c and k cannot exceed n")
    denominator = math.comb(n, k)
    return {"pass_at_k": 1 - math.comb(n - c, k) / denominator,
            "pass_all_k": math.comb(c, k) / denominator}


def interval(values) -> dict:
    values = list(values)
    if not values or any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
        raise ValueError("an interval needs finite numeric observations")
    n, mean = len(values), statistics.mean(values)
    sd = statistics.stdev(values) if n > 1 else None
    half = 1.96 * sd / math.sqrt(n) if sd is not None else None
    return {"n": n, "mean": mean, "sd": sd,
            "low": mean - half if half is not None else None,
            "high": mean + half if half is not None else None}


def difference(before, after) -> dict:
    a, b = interval(before), interval(after)
    mean = b["mean"] - a["mean"]
    half = (1.96 * math.sqrt(a["sd"] ** 2 / a["n"] + b["sd"] ** 2 / b["n"])
            if a["sd"] is not None and b["sd"] is not None else None)
    return {"mean": mean, "low": mean - half if half is not None else None,
            "high": mean + half if half is not None else None,
            "before_n": a["n"], "after_n": b["n"]}


def percentile(values, percent: float) -> float:
    values = list(values)
    interval(values)  # validate finite, nonempty observations
    if type(percent) not in (int, float) or not math.isfinite(percent) or not 0 <= percent <= 100:
        raise ValueError("percentile must lie between zero and 100")
    values.sort()
    position = (len(values) - 1) * percent / 100
    left, right = math.floor(position), math.ceil(position)
    return values[left] + (values[right] - values[left]) * (position - left)


def threshold_verdict(result: dict, bar: float) -> str:
    if not math.isfinite(bar) or not 0 <= bar <= 1:
        raise ValueError("a rate threshold must be between zero and one")
    if result["low"] is None or result["high"] is None:
        return "unsettled"
    if result["low"] > bar:
        return "met"
    return "missed" if result["high"] < bar else "unsettled"


def regression(result: dict) -> bool:
    return result["high"] is not None and result["high"] < 0


def size_sweeps(scores, pilot_tasks: int, target_tasks: int, delta: float, k: int) -> dict:
    for name, value in (("pilot_tasks", pilot_tasks), ("target_tasks", target_tasks), ("k", k)):
        _integer(value, name)
    scores = list(scores)
    measured = interval(scores)
    if len(scores) < 3 or any(not 0 <= score <= 1 for score in scores):
        raise ValueError("pilot needs at least three sweep scores between zero and one")
    if type(delta) not in (int, float) or not math.isfinite(delta) or not 0 < delta <= 1:
        raise ValueError("delta must be a positive rate difference, at most one")
    fallback = measured["sd"] == 0
    sigma = 1 / target_tasks if fallback else measured["sd"] * math.sqrt(pilot_tasks / target_tasks)
    n = max(k, 2, math.ceil(2 * sigma ** 2 * (2.80 / delta) ** 2))
    return {"pilot_tasks": pilot_tasks, "pilot_sweeps": len(scores), "pilot_sd": measured["sd"],
            "target_tasks": target_tasks, "scaled_sd": sigma, "zero_spread_fallback": fallback,
            "delta": delta, "k": k, "sweeps_per_arm": n, "runs_both_arms": 2 * n * target_tasks}
