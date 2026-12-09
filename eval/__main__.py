"""Offline final-project evaluation commands. No command here authorizes live calls."""
from __future__ import annotations

import argparse
import contextlib
import json
from pathlib import Path
import sys

import yaml

from eval.manifest import coverage, load_manifest
from eval.metrics import size_sweeps
from eval.report import analyze, read_arm
from harness import ROOT, records, runner

DEFAULT_MANIFEST = ROOT / "eval/golden/v1/manifest.yaml"


def _select(entries, ids):
    if not ids:
        return entries
    if len(set(ids)) != len(ids) or set(ids) - {e["id"] for e in entries}:
        raise ValueError("selection contains duplicate or unknown task IDs")
    return [e for e in entries if e["id"] in ids]


def _binding(manifest, entries, k, *, synthetic=True):
    return {"manifest_sha256": manifest["sha256"],
            "task_sha256": {e["file"]: manifest["task_sha256"][e["file"]] for e in entries},
            "task_ids": [e["id"] for e in entries], "k": k, "synthetic": synthetic}


def read_bound_arm(folder, manifest, k):
    receipt = folder / "evaluation.json"
    entries = manifest["tasks"]
    bound = receipt.exists()
    rows = read_arm(folder)
    if bound:
        binding = json.loads(receipt.read_text(encoding="utf-8"))
        entries = _select(entries, binding["task_ids"])
        synthetic = binding.get("synthetic")
        if type(synthetic) is not bool or any(r.get("free") is not synthetic for r in rows):
            raise ValueError("receipt synthetic flag differs from the saved records")
        if binding != _binding(manifest, entries, k, synthetic=synthetic):
            raise ValueError("manifest, task files or k changed since these runs")
    return rows, entries, bound


def report_arm(folder, manifest, k, allow_free=False, judgments=None):
    rows, entries, bound = read_bound_arm(folder, manifest, k)
    bundle = json.loads(judgments.read_text(encoding="utf-8")) if judgments else None
    result = analyze(rows, entries, k, allow_free=allow_free, judge_bundle=bundle, manifest=manifest)
    result.update(manifest_bound=bound, manifest_sha256=manifest["sha256"], manifest_path=manifest.get("source_path"),
                  task_sha256={e["file"]: manifest["task_sha256"][e["file"]] for e in entries})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "report", "run", "judge-validate", "judge-run", "gate"):
        p = commands.add_parser(name)
        p.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
        p.add_argument("--root", type=Path, default=ROOT)
        if name == "validate":
            p.add_argument("--require-complete", action="store_true")
        else:
            p.add_argument("--k", type=int, default=3)
        if name in ("report", "judge-validate"):
            p.add_argument("folder", type=Path)
            p.add_argument("--allow-free", action="store_true")
            p.add_argument("--judgments", type=Path, required=name == "judge-validate")
        if name == "judge-run":
            p.add_argument("folder", type=Path)
            p.add_argument("--config", type=Path, required=True)
            p.add_argument("--calibration", type=Path, required=True)
            p.add_argument("--responses", type=Path, required=True, help="Scripted response text; no live backend")
        if name == "gate":
            p.add_argument("before", type=Path)
            p.add_argument("after", type=Path)
            p.add_argument("--thresholds", required=True, type=Path)
            p.add_argument("--before-judgments", type=Path)
            p.add_argument("--after-judgments", type=Path)
            p.add_argument("--allow-free", action="store_true")
        if name == "run":
            p.add_argument("--arm", required=True)
            p.add_argument("--sweeps", type=int, default=3)
            p.add_argument("--backend", default="never-stops")
            p.add_argument("--task-id", action="append")
            p.add_argument("--set", dest="overrides", action="append", default=[])
    p = commands.add_parser("size")
    p.add_argument("--pilot-report", required=True, type=Path)
    p.add_argument("--target-tasks", required=True, type=int)
    p.add_argument("--delta", required=True, type=float)
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--allow-free", action="store_true")
    p = commands.add_parser("inventory", help="Inventory saved tasks and historical run evidence")
    p.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        if args.command == "size":
            pilot = json.loads(args.pilot_report.read_text(encoding="utf-8"))
            if pilot["synthetic"] and not args.allow_free:
                raise ValueError("scripted scores cannot size a live measurement")
            if pilot.get("manifest_bound") is not True or pilot.get("score_basis") != "grounded_checks_only":
                raise ValueError("pilot sizing requires a bound, grounded-checks-only report")
            if (pilot["overall"]["tasks"] < 5 or pilot.get("strata", {}).get("should-not-act", {}).get("tasks", 0) < 1
                    or pilot.get("coverage", {}).get("present_launch_tasks", 0) < 1
                    or pilot.get("k") != args.k or not 1 <= args.k <= 3):
                raise ValueError("pilot requires five tasks, should-not-act and launch cases, and the same fixed k <= 3")
            result = size_sweeps(pilot["overall"]["sweep_scores"], pilot["overall"]["tasks"], args.target_tasks, args.delta, args.k)
            result.update(synthetic=pilot["synthetic"], pilot_report=str(args.pilot_report))
            if not pilot["synthetic"]:
                result["estimated_cost_both_arms_usd"] = result["runs_both_arms"] * pilot["cost_usd"]["mean"]
        elif args.command == "inventory":
            from eval.inventory import inventory
            result = inventory(args.root)
        else:
            manifest = load_manifest(args.manifest, args.root)
            entries = manifest["tasks"]
            if args.command == "validate":
                result = coverage(entries)
                if args.require_complete and not result["complete"]:
                    raise ValueError("missing launch variants: " + ", ".join(result["missing"]))
            elif args.command == "run":
                if not runner.is_free(args.backend):
                    raise ValueError("offline only: this command refuses real-model backends")
                if args.k < 1 or args.sweeps < args.k:
                    raise ValueError("sweeps must be at least the positive fixed k")
                entries = _select(entries, args.task_id)
                folder = records.arm_dir(args.arm, free=True)
                binding = _binding(manifest, entries, args.k)
                receipt = folder / "evaluation.json"
                if folder.exists() and list(folder.glob("*.json")) and (not receipt.exists() or json.loads(receipt.read_text()) != binding):
                    raise ValueError("arm already belongs to a different or unbound evaluation")
                folder.mkdir(parents=True, exist_ok=True)
                receipt.write_text(json.dumps(binding, indent=2) + "\n", encoding="utf-8")
                with contextlib.redirect_stdout(sys.stderr):
                    runner.run_arm([e["file"] for e in entries], args.arm, args.sweeps, args.overrides,
                                   args.backend, jobs=1, root=args.root)
                result = report_arm(folder, manifest, args.k, allow_free=True)
                if result["sweeps"] != args.sweeps:
                    raise ValueError("existing arm has a different sweep count; use a fresh arm")
            elif args.command == "judge-run":
                from eval.judge_runner import run_judge, ScriptedResponses, load_json, save_bundle
                rows, entries, bound = read_bound_arm(args.folder, manifest, args.k)
                result = analyze(rows, entries, args.k, allow_free=True)
                if not result['synthetic'] or not bound:
                    raise ValueError('offline judge requires a bound synthetic arm')
                target = args.folder / 'judgments' / 'bundle.json'
                if target.exists():
                    raise ValueError('judge bundle already exists; keep it or use a fresh arm directory')
                config = yaml.safe_load(args.config.read_text(encoding='utf-8'))
                calibration = load_json(args.calibration)
                complete = ScriptedResponses(load_json(args.responses))
                bundle = run_judge(rows, manifest, config, calibration, complete=complete, root=args.root)
                save_bundle(bundle, target)
                result = {'bundle': str(target), 'synthetic': True, 'verdicts': len(bundle['verdicts'])}
            elif args.command == "gate":
                from eval.gate import compare, source_evidence
                spec = yaml.safe_load(args.thresholds.read_text(encoding="utf-8"))
                before = report_arm(args.before, manifest, args.k, args.allow_free, args.before_judgments)
                after = report_arm(args.after, manifest, args.k, args.allow_free, args.after_judgments)
                result = compare(before, after, spec, source_check=source_evidence(before, after, args.root))
            else:
                result = report_arm(args.folder, manifest, args.k, args.allow_free, args.judgments)
                if args.command == "judge-validate":
                    result = result["judge"]
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        print(f"eval: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
