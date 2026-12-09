"""Offline validation of human labels and saved judge verdicts. Does not generate labels."""
import hashlib
import json
import re


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def output_digest(record: dict) -> str:
    return _digest({k: record.get(k) for k in ("task", "replies", "tool_calls")})


def content_digest(record: dict) -> str:
    """Judged content identity, independent of transport IDs and timings."""
    replies = [{k: reply.get(k) for k in ("function", "text", "actions", "waiting_for")}
               if isinstance(reply, dict) else reply for reply in record.get("replies") or []]
    calls = [{k: call.get(k) for k in ("name", "input", "output", "is_error")}
             for call in record.get("tool_calls") or []]
    return _digest({"task": record.get("task"), "replies": replies, "tool_calls": calls})


def judge_version(config: dict, manifest: dict) -> str:
    if any(not isinstance(config.get(k), str) or not config[k].strip() for k in ("model", "prompt", "rubric")) or not isinstance(config.get("settings"), dict):
        raise ValueError("judge needs its own pinned model, prompt, rubric and settings")
    fingerprints = manifest.get("task_sha256")
    if (not re.fullmatch(r"[0-9a-f]{64}", str(manifest.get("sha256", "")))
            or not isinstance(fingerprints, dict) or not fingerprints
            or any(not re.fullmatch(r"[0-9a-f]{64}", str(v)) for v in fingerprints.values())):
        raise ValueError("judge version needs a loaded manifest and task file hashes")
    return _digest({"judge": config, "manifest_sha256": manifest["sha256"], "task_sha256": fingerprints})


def validate_labels(labels: list[dict], *, records: list[dict]) -> dict:
    """Validate supplied labels before inference, without synthesizing verdicts."""
    ids, hashes, contents, splits = set(), set(), set(), {"examples": [], "tuning": [], "test": []}
    saved = {r["run_id"]: r for r in records}
    if len(saved) != len(records):
        raise ValueError("duplicate saved run IDs")
    for row in labels:
        if (row.get("split") not in splits or type(row.get("label")) is not bool
                or row.get("label_source") != "human" or not row.get("reason") or not row.get("labeler")
                or not re.fullmatch(r"[0-9a-f]{64}", str(row.get("output_sha256", "")))):
            raise ValueError("labels need a split, human boolean label, reason, labeler and output hash")
        if not row.get("run_id") or row["run_id"] in ids or row["output_sha256"] in hashes:
            raise ValueError("duplicate run/output leaks across labeling splits")
        if row["run_id"] not in saved or output_digest(saved[row["run_id"]]) != row["output_sha256"]:
            raise ValueError("human label does not match the saved run output")
        content = content_digest(saved[row["run_id"]])
        if content in contents:
            raise ValueError("duplicate judged content leaks across labeling splits")
        contents.add(content)
        ids.add(row["run_id"]); hashes.add(row["output_sha256"])
        splits[row["split"]].append(row)
    if any(not rows for rows in splits.values()):
        raise ValueError("examples, tuning and held-out test splits must all be nonempty")
    if {r["label"] for r in splits["test"]} != {True, False}:
        raise ValueError("held-out test needs both human pass and fail labels")
    return splits


def validate(labels: list[dict], verdicts: list[dict], version: str, *, records: list[dict]) -> dict:
    if not version:
        raise ValueError("judge version is required")
    splits = validate_labels(labels, records=records)
    test = {r["run_id"]: r for r in splits["test"]}
    positive = sum(r["label"] for r in test.values())
    negative = len(test) - positive
    seen, tp, tn = set(), 0, 0
    for v in verdicts:
        label = test.get(v.get("run_id"))
        if not label or v["run_id"] in seen:
            raise ValueError("verdict must name each held-out run exactly once")
        if v.get("judge_version") != version or v.get("output_sha256") != label["output_sha256"] or type(v.get("passed")) is not bool:
            raise ValueError("stale output, changed judge version or nonboolean verdict")
        seen.add(v["run_id"])
        tp += label["label"] and v["passed"]
        tn += not label["label"] and not v["passed"]
    if seen != set(test):
        raise ValueError("missing held-out verdicts")
    tpr, tnr = tp / positive, tn / negative
    return {"judge_version": version, "test_count": len(test), "human_pass_count": positive,
            "human_fail_count": negative, "tpr": tpr, "tnr": tnr,
            "usable": tpr + tnr > 1.1, "split_counts": {s: len(rows) for s, rows in splits.items()}}


def validate_independence(config, calibration):
    """Only explicitly confirmed human decisions can validate the version-2 judge."""
    if config.get('evidence_version', 1) != 2:
        return
    version = config.get('rubric_version')
    confirmed = calibration.get('rubric_confirmed_by')
    if (not version or calibration.get('rubric_version') != version
            or not isinstance(confirmed, list) or not confirmed
            or any(not isinstance(name, str) or not name.strip() for name in confirmed)
            or any(label.get('model_assisted') is not False or label.get('labeler') not in confirmed
                   for label in calibration.get('labels', []))):
        raise ValueError('version-2 calibration needs rubric acknowledgment and explicit independent human labels')
