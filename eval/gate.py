"""Offline two-arm analysis. Publication and operational approval are external evidence."""
import math
import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

import yaml

from eval.manifest import STRATA
from eval.metrics import difference, regression, threshold_verdict
from harness.settings import load_settings

SCOPES = ("overall", "launch", *STRATA)
METRICS = ("pass_at_1", "pass_at_k", "pass_all_k")


def _number(value, name, maximum=None):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or (maximum is not None and value > maximum):
        raise ValueError(f"invalid threshold {name}")


def validate_thresholds(spec):
    if spec.get("version") != 1 or spec.get("status") not in ("draft", "preregistered"):
        raise ValueError("thresholds need version 1 and draft/preregistered status")
    k = spec.get("k")
    if type(k) is not int or k < 1:
        raise ValueError("thresholds need a positive fixed k")
    rows = spec.get("thresholds")
    if not isinstance(rows, list) or not rows:
        raise ValueError("thresholds cannot be empty")
    ids, scopes = set(), set()
    for row in rows:
        if (not isinstance(row.get("id"), str) or not row["id"] or row["id"] in ids
                or row.get("metric") not in METRICS or row.get("stratum") not in SCOPES):
            raise ValueError("threshold IDs must be unique, with a supported metric and scope")
        ids.add(row["id"]); scopes.add(row["stratum"])
        for field in ("bar", "pilot_sd"):
            if row.get(field) is None and spec["status"] == "draft":
                continue
            _number(row.get(field), field, 1)
        n = row.get("sweeps")
        if not (n is None and spec["status"] == "draft") and (type(n) is not int or n < max(2, k)):
            raise ValueError("threshold sweeps must be at least k and two")
    if scopes != set(SCOPES):
        raise ValueError("thresholds must cover overall, launch and all four strata")
    for key in ("cost_p99_usd", "turn_latency_max_s"):
        value = spec.get("limits", {}).get(key)
        if value is not None:
            _number(value, key)
    if spec["status"] == "preregistered":
        if not re.fullmatch(r"[0-9a-f]{64}", str(spec.get("manifest_sha256", ""))) or not spec.get("task_sha256"):
            raise ValueError("preregistered thresholds must bind a manifest and task hashes")
        if not re.fullmatch(r"[0-9a-f]{40}", str(spec.get("preregistration", {}).get("commit", ""))):
            raise ValueError("preregistration needs its commit receipt")
    return spec


def _group(report, scope):
    return report.get(scope) if scope in ("overall", "launch") else report["strata"].get(scope)


def _values(report, scope, metric):
    if metric == "pass_at_1":
        group = _group(report, scope)
        return group["sweep_scores"] if group else []
    return [t[metric] for t in report["tasks"].values()
            if scope == "overall" or (scope == "launch" and t.get("provenance") == "launch") or t["stratum"] == scope]


def source_evidence(before, after, root):
    """Read local git objects to check the requested model-only experiment isolation."""
    def git(*args, raw=False):
        p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=not raw, timeout=30)
        if p.returncode:
            raise ValueError("source revision unavailable locally")
        return p.stdout
    try:
        a, b = before["configuration"], after["configuration"]
        if any(not re.fullmatch(r"[0-9a-f]{40}", str(c.get("commit", ""))) for c in (a, b)):
            raise ValueError("invalid source commit identifier")
        def matches_source(report, files):
            if not files:
                return False
            for path, digest in files.items():
                if (not isinstance(path, str) or Path(path).is_absolute() or ".." in Path(path).parts
                        or not re.fullmatch(r"[0-9a-f]{64}", str(digest))):
                    return False
                saved = git("show", f"{report['configuration']['commit']}:{path}", raw=True)
                if hashlib.sha256(saved).hexdigest() != digest:
                    return False
            return True
        task_bindings = all(matches_source(r, r.get("task_sha256")) for r in (before, after))
        manifest_bindings = all(matches_source(r, {r.get("manifest_path"): r.get("manifest_sha256")})
                                for r in (before, after))
        files = git("diff", "--name-only", a["commit"], b["commit"]).splitlines()
        unexpected = sorted(set(files) - {"settings.yaml", "pricing.yaml"})
        raw_settings = [git("show", f"{c['commit']}:settings.yaml") for c in (a, b)]
        settings = [yaml.safe_load(s) for s in raw_settings]
        with tempfile.TemporaryDirectory() as folder:
            digests = []
            for n, text in enumerate(raw_settings):
                path = Path(folder) / f"settings-{n}.yaml"; path.write_text(text, encoding="utf-8")
                digests.append(load_settings(path).digest())
        digests_match = all(d == c["settings"] for d, c in zip(digests, (a, b)))
        prices = [yaml.safe_load(git("show", f"{c['commit']}:pricing.yaml")) for c in (a, b)]
        allowed_models = {a["model"], b["model"]}
        for price in prices:
            for model in (a["model"], b["model"]):
                matches = [key for key in price["models"] if model.startswith(key)]
                if matches: allowed_models.add(max(matches, key=len))
        fixed_prices = [{**{key: value for key, value in p.items() if key not in ("models", "read_date", "source")},
                         "models": {key: value for key, value in p["models"].items() if key not in allowed_models}}
                        for p in prices]
        prices_isolated = fixed_prices[0] == fixed_prices[1]
        models_match = all(s.get("model") == c["model"] for s, c in zip(settings, (a, b)))
        fixed = [{key: value for key, value in s.items() if key != "model"} for s in settings]
        verified = (not unexpected and fixed[0] == fixed[1] and models_match and digests_match
                    and prices_isolated and task_bindings and manifest_bindings and a["model"] != b["model"])
        return {"verified": verified, "changed_files": files, "unexpected_files": unexpected,
                "non_model_settings_equal": fixed[0] == fixed[1], "record_models_match_source": models_match,
                "record_settings_digests_match": digests_match, "pricing_changes_isolated": prices_isolated,
                "record_tasks_match_source": task_bindings, "record_manifest_matches_source": manifest_bindings}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        return {"verified": False, "reason": str(exc)}


def compare(before, after, spec, *, source_check=None):
    validate_thresholds(spec)
    if before["arm"] == after["arm"]:
        raise ValueError("comparison needs two distinct arm names")
    if before["k"] != after["k"] or before["k"] != spec["k"] or set(before["tasks"]) != set(after["tasks"]):
        raise ValueError("arms must use the same tasks and fixed k")
    for key in ("manifest_sha256", "task_sha256"):
        if before.get(key) != after.get(key):
            raise ValueError("arms have different manifest/task bindings")
        if spec.get(key) is not None and spec[key] != before.get(key):
            raise ValueError("threshold binding differs from the measured tasks")
    for key in ("backend", "switches"):
        if before["configuration"][key] != after["configuration"][key]:
            raise ValueError("model-change arms changed backend or switches")
    for key in ("judge_version", "calibration_sha256"):
        if (before.get("judge") or {}).get(key) != (after.get("judge") or {}).get(key):
            raise ValueError("judge or calibration changed between arms")
    blockers = ["preregistration publication before measurement is not independently verified offline"]
    if not source_check or not source_check.get("verified"):
        blockers.append("model-only source/configuration difference is not verified")
    if spec["status"] != "preregistered":
        blockers.append("thresholds are a draft, not preregistered")
    for name, arm in (("before", before), ("after", after)):
        if arm["synthetic"]: blockers.append(f"{name}: synthetic runs are not release evidence")
        if not arm.get("manifest_bound"): blockers.append(f"{name}: manifest is not bound")
        if not arm["coverage"]["complete"]: blockers.append(f"{name}: launch coverage is incomplete")
        if arm["pending_judgments"]: blockers.append(f"{name}: semantic judgments are pending")
        if any(s not in arm["strata"] for s in STRATA): blockers.append(f"{name}: one or more strata are missing")
    results = []
    for row in spec["thresholds"]:
        group = _group(after, row["stratum"])
        observed = group.get(row["metric"]) if group else None
        enough = row.get("sweeps") is not None and min(before["sweeps"], after["sweeps"]) >= row["sweeps"]
        if not enough: blockers.append(f"{row['id']}: required sweeps are missing or not yet sized")
        verdict = threshold_verdict(observed, row["bar"]) if observed and row.get("bar") is not None else "unsettled"
        if not enough: verdict = "unsettled"
        results.append({**row, "observed": observed, "verdict": verdict})
    changes = {}
    metrics = sorted({row["metric"] for row in spec["thresholds"]})
    for s in STRATA:
        per_metric = {}
        for metric in metrics:
            a, b = _values(before, s, metric), _values(after, s, metric)
            per_metric[metric] = difference(a, b) if a and b else None
        observed_regression = any(d is not None and regression(d) for d in per_metric.values())
        unknown = any(d is None or d["low"] is None or d["high"] is None for d in per_metric.values())
        changes[s] = {"metrics": per_metric, "regression": True if observed_regression else None if unknown else False}
        if unknown: blockers.append(f"{s}: regression interval cannot be estimated for every required metric")
    limits = []
    for field, observed in (("cost_p99_usd", after["cost_usd"]["p99"]),
                            ("turn_latency_max_s", after["latency_s"]["slowest_turn"])):
        bar = spec.get("limits", {}).get(field)
        if field == "turn_latency_max_s" and after["latency_s"].get("runs_without_turn_latency", after["runs"]):
            observed = None
        verdict = "unsettled" if bar is None or observed is None else "met" if observed <= bar else "missed"
        limits.append({"metric": field, "limit": bar, "observed": observed, "verdict": verdict})
    verdicts = [r["verdict"] for r in results + limits]
    statistical = "hold" if "missed" in verdicts or any(c["regression"] for c in changes.values()) else (
        "cannot_be_settled" if "unsettled" in verdicts or any(c["regression"] is None for c in changes.values()) else "ship")
    return {"before_arm": before["arm"], "after_arm": after["arm"], "k": spec["k"],
            "statistical_verdict": statistical, "verdict": "hold" if statistical == "hold" else "cannot_be_settled",
            "release_ready": False, "blockers": blockers, "thresholds": results, "limits": limits,
            "stratum_changes": changes, "source_check": source_check,
            "scenarios": {arm["arm"]: {t: v for t, v in arm["tasks"].items() if v.get("provenance") == "launch"}
                          for arm in (before, after)},
            "cost_latency": {arm["arm"]: {"cost_usd": arm["cost_usd"], "latency_s": arm["latency_s"],
                                          "judge": arm.get("judge")} for arm in (before, after)},
            "reopen_when": "Resolve every blocker, meet all bars and limits, and show no stratum regression; obtain publication and operations evidence."}
