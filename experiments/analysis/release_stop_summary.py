"""Offline audit of the December 10 user-stopped comparison; no model calls.

Run from the repository root: .venv/bin/python -m experiments.analysis.release_stop_summary
This reads saved attempts and writes descriptive evidence, never a release gate.
"""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from eval.__main__ import read_bound_arm
from eval.gate import source_evidence
from eval.manifest import load_manifest
from eval.report import analyze

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "experiments/evidence/release-stop-20261210"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    manifest = load_manifest(ROOT / "eval/golden/v1/pass5-manifest.yaml", ROOT)
    entries = manifest["tasks"]
    by_id = {e["id"]: e for e in entries}
    summaries, reports, inventory = {}, {}, {}
    for side in ("current", "candidate"):
        arm = f"model-{side}-final"
        folder = ROOT / "results" / arm
        receipt_path = folder.parent / f"{arm}-runner.json"
        receipt = json.loads(receipt_path.read_text())
        rows, selected, bound = read_bound_arm(folder, manifest, 3)
        assert bound and selected == entries
        records = {r["run_id"]: r for r in rows}
        assert len(records) == len(receipt["completed"]) == len(rows)
        order = receipt["plan"]["tasks"]
        assert len(order) == 36 and receipt["plan"]["protocol"]["sweeps_per_arm"] == 175
        for index, saved in enumerate(receipt["completed"]):
            row = records[saved["run_id"]]
            assert (row["sweep"], row["task"]) == (index // 36 + 1, order[index % 36]["id"])
            assert row["outcome"] == "completed" and row["error"] is None
            assert row["check"]["passed"] is row["passed"] and row["dirty"] is False
            assert row["commit"] == receipt["source"]["commit"]
            assert row["unpriced_calls"] == 0
            assert row["model"] in (None, receipt["plan"]["requested_model"])
            for suffix, key in ((".json", "record_sha256"), (".trace.jsonl", "trace_sha256"),
                                (".spans.jsonl", "spans_sha256")):
                if saved.get(key):
                    path = folder / (row["run_id"] + suffix)
                    assert digest(path) == saved[key], path
            assert row["_trace"][-1]["type"] == "run_end"
            assert row["_trace"][-1]["passed"] is row["passed"]
        full, remainder = divmod(len(rows), 36)
        prefix = [r for r in rows if r["sweep"] <= full]
        report = analyze(prefix, entries, 3)
        report.update(manifest_bound=True, manifest_sha256=manifest["sha256"],
                      manifest_path=manifest["source_path"], task_sha256=manifest["task_sha256"],
                      interpretation="Descriptive full-sweep prefix only; stopped before 175 sweeps; no semantic judgments or release acceptance.")
        reports[side] = report
        save(f"{side}-grounded-full-sweeps.json", report)
        incomplete = [r["run_id"] for r in rows if r.get("_usage_incomplete") or any(
            e.get("type") == "end" and "live evaluation stopped (" in str(e.get("detail", ""))
            for e in r["_trace"])]
        per_task = {}
        for entry in entries:
            group = [r for r in rows if r["task"] == entry["id"]]
            per_task[entry["id"]] = {"completed": len(group), "grounded_pass": sum(r["passed"] for r in group),
                "grounded_fail": sum(not r["passed"] for r in group), "judge_required": entry["judge_required"],
                "failure_reasons": dict(Counter(r["check"]["reason"] for r in group if not r["passed"]))}
        extra = [p for p in folder.glob("*.trace.jsonl") if p.name.removesuffix(".trace.jsonl") not in records]
        assert len(extra) == 1
        trace = extra[0]
        events = [json.loads(line) for line in trace.read_text().splitlines() if line.strip()]
        start = events[0]
        assert start["type"] == "run_start" and not any(e["type"] == "run_end" for e in events)
        assert receipt["active"] == {"arm": arm, "sweep": start["sweep"], "task": start["task"]}
        assert start["sweep"] == full + 1 and start["task"] == order[remainder]["id"]
        assert not trace.with_name(start["run_id"] + ".json").exists()
        calls = [e for e in events if e["type"] == "model_call"]
        interrupted = {"run_id": start["run_id"], "task": start["task"], "sweep": start["sweep"],
            "started": start["at"], "last_saved_event_at": events[-1]["at"],
            "last_saved_event_type": events[-1]["type"], "event_count": len(events),
            "state_path": f"state/evaluation/{arm}/attempt-{len(rows)+1:04d}",
            "trace": str(trace.relative_to(ROOT)),
            "spans": str(trace.with_name(start["run_id"] + ".spans.jsonl").relative_to(ROOT)),
            "completed_model_calls_observed": len(calls),
            "observed_cost_usd": sum(e.get("cost_usd", 0) for e in calls),
            "status": "interrupted by user stop; no final record/check/judgment; full in-flight usage and cost unknown"}
        latencies = [v for r in rows for v in r.get("turn_latency_s", [])]
        summaries[side] = {"arm": arm, "model": receipt["plan"]["requested_model"],
            "source": receipt["source"], "planned_sweeps": 175, "planned_runs": 6300,
            "completed_runs": len(rows), "full_sweeps": full, "completed_tasks_in_next_sweep": remainder,
            "started_attempts": len(rows) + 1, "grounded_pass": sum(r["passed"] for r in rows),
            "grounded_fail": sum(not r["passed"] for r in rows),
            "retained_interrupted_or_bounded_completed_runs": len(receipt.get("retained_failures", {})),
            "semantic_judgments": 0, "semantic_judgments_required_on_completed_runs": sum(by_id[r["task"]]["judge_required"] for r in rows),
            "automated_only_completed_runs": sum(not by_id[r["task"]]["judge_required"] for r in rows),
            "observed_completed_cost_usd": sum(r["cost_usd"] for r in rows),
            "complete_total_cost_usd": None, "usage_incomplete_completed_runs": incomplete,
            "end_reasons": dict(Counter(reason for r in rows for reason in r.get("end_reasons", []))),
            "slowest_observed_turn_s": max(latencies), "observed_turns_over_60s": sum(v > 60 for v in latencies),
            "runs_without_turn_latency": sum(not r.get("turn_latency_s") for r in rows),
            "interrupted_attempt": interrupted, "per_task": per_task}
        for path in sorted([receipt_path, *folder.iterdir()]):
            if path.is_file():
                inventory[str(path.relative_to(ROOT))] = {"sha256": digest(path), "bytes": path.stat().st_size}
    excluded = ROOT / "results/discarded/model-current-final-runtime-mismatch"
    for path in sorted(excluded.rglob("*")):
        if path.is_file():
            inventory[str(path.relative_to(ROOT))] = {"sha256": digest(path), "bytes": path.stat().st_size}
    source_check = source_evidence(reports["current"], reports["candidate"], ROOT)
    assert source_check["verified"]
    summary = {"version": 1, "status": "stopped early by Abraham; no new paid calls authorized",
        "original_plan": "eval/thresholds/model-release.yaml", "original_design_unchanged": True,
        "score_basis": "grounded_checks_only; all completed runs included in counts; full prefixes descriptive only",
        "source_check": source_check, "arms": summaries,
        "unsettled_release_criteria": {name: "cannot be settled at this budget" for name in (
            "combined_semantic_reliability_bars", "minimum_improvement_and_non_regression",
            "complete_cost_p99", "computed_figures_rerun", "final_175_sweep_release_measurement")},
        "latency": {"current": "observed failure: six saved turns exceed the 60-second limit",
                    "candidate": "no observed violation in completed runs; full criterion cannot be settled at this budget"},
        "decision": "No accepted model upgrade; retain current mini by the published fallback. Production release remains no-go.",
        "excluded_collection": "results/discarded/model-current-final-runtime-mismatch/EXCLUSION.json"}
    save("summary.json", summary)
    (OUT / "saved-files.sha256.json.gz").write_bytes(gzip.compress(
        (json.dumps(inventory, sort_keys=True, indent=2) + "\n").encode(), mtime=0))
    print(json.dumps({side: {k: v for k, v in data.items() if k not in ("per_task", "usage_incomplete_completed_runs")}
                      for side, data in summaries.items()}, indent=2))


if __name__ == "__main__":
    main()
