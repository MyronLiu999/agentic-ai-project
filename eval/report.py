"""Recompute evaluation from complete, homogeneous task-by-sweep grids."""
from __future__ import annotations

import json
import hashlib
import math
from pathlib import Path

from eval.manifest import STRATA, coverage
from eval.metrics import interval, pass_rates, percentile
from eval.trajectory import trajectory
from harness.formats import OUTCOMES, UNFINISHED


def read_arm(folder: Path) -> list[dict]:
    folder = Path(folder)
    reviewed = {}
    for receipt in folder.parent.glob('*-runner.json'):
        saved = json.loads(receipt.read_text())
        if folder.name in {a['name'] for a in saved.get('plan', {}).get('arms', {}).values()}:
            reviewed.update(saved.get('retained_failures', {}))
    rows = []
    for path in sorted(folder.glob("*.json")):
        if path.name == "evaluation.json":
            continue
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or "run_id" not in value:
            raise ValueError(f"not a run record: {path}")
        trace = path.with_suffix(".trace.jsonl")
        value["_trace"] = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines() if line.strip()] if trace.exists() else []
        value["_trace_missing"] = not trace.exists()
        if value['run_id'] in reviewed:
            review = reviewed[value['run_id']]
            if review.get('record_sha256') != hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError('reviewed failure record changed')
            value['_usage_incomplete'] = review.get('cost_and_usage_complete') is False
        rows.append(value)
    if not rows:
        raise ValueError(f"no run records in {folder}")
    return rows


def _numeric(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite nonnegative number")


def _validate(rows, entries, k, allow_free):
    if not rows or not entries or type(k) is not int or k < 1:
        raise ValueError("records, tasks and a positive integer k are required")
    by_id = {e["id"]: e for e in entries}
    if len(by_id) != len(entries):
        raise ValueError("duplicate manifest ids")
    if any(type(r.get("free")) is not bool for r in rows):
        raise ValueError("records must state whether they are free")
    free = {r["free"] for r in rows}
    if len(free) != 1 or (True in free and not allow_free):
        raise ValueError("scripted runs are not evidence; never mix free and real runs")
    synthetic = True in free
    models = {r.get("model") for r in rows if r.get("model") is not None}
    if len(models) > 1 or (not synthetic and not models):
        raise ValueError("an arm must have one model")
    config, pairs, run_ids = set(), set(), set()
    for r in rows:
        if r.get("task") not in by_id or type(r.get("sweep")) is not int or r["sweep"] < 1:
            raise ValueError("unknown task or invalid sweep")
        if r.get("task_file", "").replace("\\", "/") != by_id[r["task"]]["file"]:
            raise ValueError("record task path differs from manifest")
        pair = r["task"], r["sweep"]
        if pair in pairs or not r.get("run_id") or r["run_id"] in run_ids:
            raise ValueError("duplicate task/sweep or run id")
        pairs.add(pair); run_ids.add(r["run_id"])
        if r.get("outcome") not in OUTCOMES or r["outcome"] in UNFINISHED:
            raise ValueError("unfinished records cannot settle a measurement")
        if type(r.get("passed")) is not bool or r.get("check", {}).get("passed") is not r["passed"]:
            raise ValueError("missing or contradictory grounded pass flags")
        if not synthetic and (r.get("dirty") is not False or not r.get("commit")):
            raise ValueError("evidence needs a recorded clean source revision")
        if r.get("unpriced_calls") != 0:
            raise ValueError("unpriced model calls cannot support cost claims")
        for name, value in (("cost_usd", r.get("cost_usd")), ("tokens.total", r.get("tokens", {}).get("total")),
                            ("latency_s", r.get("latency_s"))):
            _numeric(value, name)
        if not isinstance(r.get("turn_latency_s", []), list):
            raise ValueError("turn latencies must be a list when available")
        for value in r.get("turn_latency_s", []):
            _numeric(value, "turn_latency_s")
        keys = ("arm", "model", "backend", "settings", "switches", "commit")
        if any(r.get(key) is None for key in keys if key != "model"):
            raise ValueError("record lacks configuration identity")
        if r.get("model") is None and r.get("model_calls") != 0:
            raise ValueError("a missing model name requires zero model calls")
        config.add(json.dumps({key: r.get(key) for key in keys if key != "model"}, sort_keys=True))
    if len(config) != 1:
        raise ValueError("an arm must have one source revision and configuration")
    sweeps = sorted({s for _, s in pairs})
    if sweeps != list(range(1, max(sweeps) + 1)) or len(sweeps) < k:
        raise ValueError("sweeps must be consecutive from one and at least k")
    if pairs != {(t, s) for t in by_id for s in sweeps}:
        raise ValueError("incomplete task-by-sweep grid")
    return by_id, sweeps, synthetic


def _group(task_ids, per_task, rows, sweeps):
    selected = [r for r in rows if r["task"] in task_ids]
    scores = [sum(r["passed"] and r["outcome"] == "completed" for r in selected if r["sweep"] == s) / len(task_ids)
              for s in sweeps]
    return {"tasks": len(task_ids), "runs": len(selected), "sweep_scores": scores,
            "pass_at_1": interval(scores),
            "pass_at_k": {**interval(per_task[t]["pass_at_k"] for t in task_ids), "spread_unit": "tasks"},
            "pass_all_k": {**interval(per_task[t]["pass_all_k"] for t in task_ids), "spread_unit": "tasks"}}


def analyze(rows: list[dict], entries: list[dict], k: int, *, allow_free=False,
            judge_bundle=None, manifest=None) -> dict:
    by_id, sweeps, synthetic = _validate(rows, entries, k, allow_free)
    judge = None
    if judge_bundle is not None:
        from eval.judgments import evaluate_bundle
        if manifest is None:
            raise ValueError("judged scoring requires the loaded manifest")
        judge = evaluate_bundle(judge_bundle, manifest, rows, entries)
    # Preserve the immutable grounded flags; use a separate list for combined scoring.
    scored = [{**r, "passed": r["passed"] and (judge["verdicts"].get(r["run_id"], True) if judge else True)} for r in rows]
    per_task = {}
    for task, entry in by_id.items():
        runs = [r for r in scored if r["task"] == task]
        passed = sum(r["passed"] and r["outcome"] == "completed" for r in runs)
        per_task[task] = {"n": len(runs), "passes": passed, "stratum": entry["stratum"],
                          "scenario": entry.get("scenario"), "provenance": entry["provenance"], **pass_rates(len(runs), passed, k)}
    trajectory_rows = [trajectory(r, by_id[r["task"]]["reference"], r.get("_trace", [])) for r in rows]
    pending = 0 if judge else sum(by_id[r["task"]]["judge_required"] for r in rows)
    missing_turns = sum(not r.get("turn_latency_s") for r in rows)
    slowest_observed = max((x for r in rows for x in r.get("turn_latency_s", [])), default=None)
    result = {"arm": rows[0]["arm"], "k": k, "runs": len(rows), "sweeps": len(sweeps),
            "synthetic": synthetic, "score_basis": "grounded_and_judged" if judge else "grounded_checks_only",
            "pending_judgments": pending, "judge": judge,
            "configuration": {**{key: rows[0][key] for key in ("backend", "settings", "switches", "commit")},
                              "model": next((r["model"] for r in rows if r.get("model") is not None), None)},
            "release_ready": False, "release_note": "requires preregistered thresholds, bound manifest, judgments and complete launch coverage",
            "coverage": coverage(entries), "tasks": per_task,
            "overall": _group(set(by_id), per_task, scored, sweeps),
            "launch": _group({t for t, e in by_id.items() if e["provenance"] == "launch"}, per_task, scored, sweeps)
                      if any(e["provenance"] == "launch" for e in entries) else None,
            "strata": {s: _group({t for t, e in by_id.items() if e["stratum"] == s}, per_task, scored, sweeps)
                       for s in STRATA if any(e["stratum"] == s for e in entries)},
            "cost_usd": {"total": sum(r["cost_usd"] for r in rows), **interval(r["cost_usd"] for r in rows),
                         "p50": percentile([r["cost_usd"] for r in rows], 50),
                         "p99": percentile([r["cost_usd"] for r in rows], 99)},
            "tokens": interval(r["tokens"]["total"] for r in rows),
            "latency_s": {**interval(r["latency_s"] for r in rows), "slowest": max(r["latency_s"] for r in rows),
                          "p50": percentile([r["latency_s"] for r in rows], 50),
                          "p99": percentile([r["latency_s"] for r in rows], 99),
                          "slowest_turn": None if missing_turns else slowest_observed,
                          "slowest_observed_turn": slowest_observed, "runs_without_turn_latency": missing_turns},
            "trajectory": {"no_tool_runs": sum(t["no_tool"] for t in trajectory_rows),
                           "runs_with_unknown_orphans": sum(t["orphan_reads"] is None for t in trajectory_rows),
                           "per_run": {r["run_id"]: t for r, t in zip(rows, trajectory_rows)}}}
    incomplete = [r['run_id'] for r in rows if r.get('_usage_incomplete') or any(
        e.get('type') == 'end' and 'live evaluation stopped (' in str(e.get('detail', ''))
        for e in r.get('_trace', []))]
    if incomplete:
        result['cost_usd']['observed_total'] = result['cost_usd']['total']
        result['cost_usd']['incomplete_runs'] = incomplete
        for field in ('total', 'mean', 'sd', 'low', 'high', 'p50', 'p99'):
            result['cost_usd'][field] = None
        result['tokens']['incomplete_runs'] = incomplete
        for field in ('mean', 'sd', 'low', 'high'):
            result['tokens'][field] = None
    return result
