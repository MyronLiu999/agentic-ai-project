"""Validate saved post-run judgments locally; never invoke a model or invent labels."""
import math

from harness import ROOT

from eval.judge import _digest, content_digest, judge_version, output_digest, validate, validate_independence


def evaluate_bundle(bundle, manifest, records, entries, *, root=ROOT):
    if bundle.get("version") != 1 or type(bundle.get("synthetic")) is not bool:
        raise ValueError("judge bundle needs version 1 and an explicit synthetic flag")
    version = judge_version(bundle["config"], manifest)
    if bundle.get("judge_version") != version:
        raise ValueError("judge configuration or task version changed; recalibrate")
    calibration = bundle["calibration"]
    validate_independence(bundle['config'], calibration)
    if bundle['config'].get('evidence_version', 1) == 2:
        from eval.evidence import check_references, evidence_digest
        identities = {r['run_id']: evidence_digest(r) for r in calibration['records']}
        if calibration.get('evidence_sha256') != identities:
            raise ValueError('saved calibration chronology changed, including examples or tuning')
        source = {r['run_id']: r for r in [*calibration['records'], *records]}
        for verdict in [*calibration['verdicts'], *bundle['verdicts']]:
            record = source.get(verdict.get('run_id'))
            if record is None or verdict.get('evidence_sha256') != evidence_digest(record):
                raise ValueError('saved judgment differs from the recorded chronology/evidence')
            check_references(verdict, record)
    if any(type(r.get("free")) is not bool or r["free"] != bundle["synthetic"]
           for r in [*records, *calibration["records"]]):
        raise ValueError("synthetic and real judge evidence cannot be mixed")
    validation = validate(calibration["labels"], calibration["verdicts"], version,
                          records=calibration["records"])
    if not validation["usable"]:
        raise ValueError("judge calibration is ineffective; fix it before scoring")
    measured_ids = {r["run_id"] for r in records}
    measured_hashes = {content_digest(r) for r in records}
    if any(r["run_id"] in measured_ids or content_digest(r) in measured_hashes for r in calibration["records"]):
        raise ValueError("calibration and measurement outputs must be disjoint")
    required_tasks = {e["id"] for e in entries if e["judge_required"]}
    required = {r["run_id"]: r for r in records if r["task"] in required_tasks}
    if len(measured_ids) != len(records):
        raise ValueError("duplicate measurement run IDs")
    verdicts, cost, tokens = {}, 0.0, 0
    for row in bundle["verdicts"]:
        rid = row.get("run_id")
        if rid not in required or rid in verdicts:
            raise ValueError("judge verdicts must cover only required runs, exactly once")
        if (row.get("judge_version") != version or row.get("output_sha256") != output_digest(required[rid])
                or type(row.get("passed")) is not bool):
            raise ValueError("stale or invalid saved judge verdict")
        if type(row.get("unpriced_calls")) is not int or row["unpriced_calls"] != 0:
            raise ValueError("judge inference must be priced")
        for field in ("cost_usd", "tokens_total", "latency_s"):
            value = row.get(field)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"invalid judge {field}")
        verdicts[rid] = row["passed"]
        cost += row["cost_usd"]
        tokens += row["tokens_total"]
    if set(verdicts) != set(required):
        raise ValueError("missing required judge verdicts")
    if bundle['config'].get('evidence_version', 1) == 2:
        from eval.judge_runner import verify_bound_bundle
        verify_bound_bundle(bundle, manifest, records, root=root)
    # Freeze the validation evidence as well as the model/prompt version. Both
    # arms must reuse this exact calibration, disjoint from each arm's outputs.
    calibration_identity = {
        "records": sorted(({"run_id": r["run_id"], "output_sha256": output_digest(r), "free": r["free"]}
                           for r in calibration["records"]), key=lambda r: r["run_id"]),
        "labels": sorted(calibration["labels"], key=lambda r: r["run_id"]),
        "verdicts": sorted(calibration["verdicts"], key=lambda r: r["run_id"])}
    if bundle['config'].get('evidence_version', 1) == 2:
        calibration_identity['evidence_sha256'] = calibration['evidence_sha256']
    return {"judge_version": version, "bundle_sha256": _digest(bundle), "validation": validation,
            "calibration_sha256": _digest(calibration_identity),
            "verdicts": verdicts, "evaluation_cost_usd": cost, "evaluation_tokens": tokens,
            "synthetic": bundle["synthetic"]}
