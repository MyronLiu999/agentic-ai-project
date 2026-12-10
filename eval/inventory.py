"""Read raw historical evidence without promoting failure signals to causal labels."""
from collections import Counter
import hashlib
import json
from pathlib import Path

import yaml

from experiments.analysis.failures import inspect_record, resolve_trace
from harness.tasks import all_task_files


def inventory(root: Path):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f"Inventory root is not a directory: {root}")
    counts, tasks, signals, stops = Counter(), Counter(), Counter(), Counter()
    excluded = {"synthetic": 0, "discarded": 0}
    failures, issues, seen, sources = [], [], set(), []
    arms = {}
    def relative(path):
        try: return Path(path).resolve().relative_to(root).as_posix()
        except ValueError: return str(path)
    for path in sorted((root / "results").rglob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            issues.append(f"{relative(path)}: {exc}"); continue
        if not isinstance(record, dict) or "run_id" not in record:
            continue
        if "discarded" in path.relative_to(root / "results").parts:
            excluded["discarded"] += 1; continue
        if record.get("free") or "_free" in path.relative_to(root / "results").parts:
            excluded["synthetic"] += 1; continue
        rid = record["run_id"]
        if rid in seen: issues.append(f"duplicate run ID: {rid}")
        seen.add(rid)
        counts["included"] += 1; tasks[record.get("task")] += 1
        passed = record.get("passed", (record.get("check") or {}).get("passed")) is True and record.get("outcome") == "completed"
        counts["passed" if passed else "failed"] += 1
        arm = arms.setdefault(record.get("arm"), {"runs": 0, "passed": 0, "failed": 0})
        arm["runs"] += 1; arm["passed" if passed else "failed"] += 1
        trace = resolve_trace(record, path, root)
        events, trace_issues = [], []
        trace_bytes = None
        try:
            trace_bytes = trace.read_bytes()
            for n, line in enumerate(trace_bytes.decode("utf-8").split("\n"), 1):
                if not line.strip(): continue
                try:
                    event = json.loads(line)
                    if not isinstance(event, dict): raise ValueError("not an event object")
                    events.append((n, event))
                except ValueError:
                    trace_issues.append(f"malformed trace at line {n}")
            for _, event in events:
                if event.get("type") == "end": stops[event.get("terminal_reason", "unknown")] += 1
        except (OSError, UnicodeError) as exc:
            trace_issues.append(f"trace unavailable: {exc}")
        sources.append({"run_id": rid, "record": relative(path), "record_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "trace": relative(trace), "trace_sha256": hashlib.sha256(trace_bytes).hexdigest() if trace_bytes is not None else None})
        issues.extend(f"{rid}: {issue}" for issue in trace_issues)
        if passed: continue
        failure = inspect_record(record, path, root)
        boundary = failure["first_failure"]["line"]
        successful = []
        for n, event in events:
            output = event.get("output")
            if isinstance(output, str):
                try: output = json.loads(output)
                except ValueError: output = None
            if (boundary is not None and n < boundary and event.get("type") == "tool_call"
                    and isinstance(output, dict) and output.get("ok") is True and not event.get("is_error")):
                successful.append({"line": n, "tool": event.get("name"), "call_id": event.get("id")})
        failure.update(record=relative(path), trace=relative(trace),
                       last_observed_success=successful[-1] if successful else None,
                       last_good_step=None, first_wrong_step=None, causal_review="pending")
        signals[failure["first_failure"]["kind"]] += 1
        failures.append(failure)
    task_files = []
    for path in all_task_files(root):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        task_files.append({"id": data["id"], "file": relative(path), "use_case": data.get("use_case"),
                           "evaluation": data.get("evaluation"), "historical_runs": tasks[data["id"]]})
    return {"included_records": counts["included"], "passed_records": counts["passed"], "failed_records": counts["failed"],
            "excluded": excluded, "arms": arms, "task_run_counts": dict(tasks), "task_files": task_files,
            "first_signal_counts": dict(signals), "terminal_reason_counts": dict(stops),
            "failures_with_trace_issues": sum(bool(f["evidence_issues"]) for f in failures),
            "failures": failures, "sources": sources, "issues": issues,
            "limits": "Successful tool execution does not prove correct content. First failure signals and last observed successes require causal review; no saturation or first-wrong-step claim is inferred."}
