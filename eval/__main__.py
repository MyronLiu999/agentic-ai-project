"""Offline final-project evaluation commands. No command here authorizes live calls."""
from __future__ import annotations

import argparse
import contextlib
import json
from pathlib import Path
import sys

import yaml

from eval.manifest import coverage, load_manifest
from eval.inventory import inventory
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


def _binding(manifest, entries, k):
    return {"manifest_sha256": manifest["sha256"],
            "task_sha256": {e["file"]: manifest["task_sha256"][e["file"]] for e in entries},
            "task_ids": [e["id"] for e in entries], "k": k, "synthetic": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("inventory", help="Inventory saved tasks and historical run evidence")
    p.add_argument("--root", type=Path, default=ROOT)
    for name in ("validate", "report", "run"):
        p = commands.add_parser(name)
        p.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
        p.add_argument("--root", type=Path, default=ROOT)
        if name == "validate":
            p.add_argument("--require-complete", action="store_true")
        else:
            p.add_argument("--k", type=int, default=3)
        if name == "report":
            p.add_argument("folder", type=Path)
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
    args = parser.parse_args(argv)
    try:
        if args.command == "inventory":
            result = inventory(args.root)
        elif args.command == "size":
            pilot = json.loads(args.pilot_report.read_text(encoding="utf-8"))
            if pilot["synthetic"] and not args.allow_free:
                raise ValueError("scripted scores cannot size a live measurement")
            if (pilot["overall"]["tasks"] < 5 or pilot.get("strata", {}).get("should-not-act", {}).get("tasks", 0) < 1
                    or pilot.get("coverage", {}).get("present_launch_tasks", 0) < 1
                    or pilot.get("k") != args.k or not 1 <= args.k <= 3):
                raise ValueError("pilot requires five tasks, should-not-act and launch cases, and the same fixed k <= 3")
            result = size_sweeps(pilot["overall"]["sweep_scores"], pilot["overall"]["tasks"], args.target_tasks, args.delta, args.k)
            result.update(synthetic=pilot["synthetic"], pilot_report=str(args.pilot_report))
            if not pilot["synthetic"]:
                result["estimated_cost_both_arms_usd"] = result["runs_both_arms"] * pilot["cost_usd"]["mean"]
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
                result = analyze(read_arm(folder), entries, args.k, allow_free=True)
                result["manifest_bound"] = True
            else:
                receipt = args.folder / "evaluation.json"
                bound = receipt.exists()
                if bound:
                    binding = json.loads(receipt.read_text(encoding="utf-8"))
                    entries = _select(entries, binding["task_ids"])
                    if binding != _binding(manifest, entries, args.k):
                        raise ValueError("manifest, task files or k changed since these runs")
                result = analyze(read_arm(args.folder), entries, args.k, allow_free=args.allow_free)
                result["manifest_bound"] = bound
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        print(f"eval: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
