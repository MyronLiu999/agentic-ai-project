"""Validate a versioned, explicit golden set without discovering extra task files."""
from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from harness import ROOT, tasks as task_files

STRATA = ("routine", "unusual", "adversarial", "should-not-act")
VARIANTS = {2: ("approved", "declined"), 3: ("detail", "changed"),
            11: ("none", "multiple"), 12: ("after", "before", "refused"),
            14: ("compacted", "later_session")}
REQUIRED = {(i, v) for i in range(1, 28) if i != 20 for v in VARIANTS.get(i, ("default",))}


def coverage(entries: list[dict]) -> dict:
    present = {(e["scenario"], e["variant"]) for e in entries if e.get("provenance") == "launch"}
    missing = sorted(REQUIRED - present)
    return {"complete": not missing, "present_launch_tasks": len(present & REQUIRED),
            "required_launch_tasks": len(REQUIRED), "missing": [f"{n}:{v}" for n, v in missing],
            "strata": {s: sum(e["stratum"] == s for e in entries) for s in STRATA}}


def load_manifest(path: Path, root: Path = ROOT) -> dict:
    path, root = Path(path), Path(root).resolve()
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("tasks"), list) or not data["tasks"]:
        raise ValueError("manifest needs version: 1 and a nonempty tasks list")
    ids, launch, fingerprints = set(), set(), {}
    for e in data["tasks"]:
        if not isinstance(e, dict):
            raise ValueError("each manifest task must be a mapping")
        for field in ("id", "file", "stratum", "provenance", "expected_choice", "oracle", "owner"):
            if not isinstance(e.get(field), str) or not e[field].strip():
                raise ValueError(f"task needs nonempty {field}")
        if e["id"] in ids:
            raise ValueError(f"duplicate task id: {e['id']}")
        ids.add(e["id"])
        if e["stratum"] not in STRATA or e["expected_choice"] not in ("act", "ask", "refuse", "stop", "confirm", "recover"):
            raise ValueError(f"{e['id']}: invalid stratum or expected choice")
        if type(e.get("judge_required")) is not bool or not isinstance(e.get("expected_end_state"), dict) or not e["expected_end_state"]:
            raise ValueError(f"{e['id']}: judge_required must be boolean and expected_end_state nonempty")
        reference = e.get("reference", {})
        if not isinstance(reference, dict) or type(reference.get("tool_call_count")) is not int or reference["tool_call_count"] < 0:
            raise ValueError(f"{e['id']}: reference needs a nonnegative tool_call_count")
        for field in ("tools", "read_tools"):
            names = reference.get(field)
            if not isinstance(names, list) or any(not isinstance(t, str) or not t for t in names) or len(set(names)) != len(names):
                raise ValueError(f"{e['id']}: reference {field} must be unique tool names")
        if not set(reference["read_tools"]) <= set(reference["tools"]):
            raise ValueError(f"{e['id']}: read tools must belong to the reference tool set")
        if e["provenance"] == "launch":
            key = (e.get("scenario"), e.get("variant"))
            if key not in REQUIRED or key in launch:
                raise ValueError(f"invalid or duplicate golden launch variant: {key}")
            launch.add(key)
        file = (root / e["file"]).resolve()
        if not file.is_relative_to(root / "tasks") or not file.is_file():
            raise ValueError(f"{e['id']}: file must exist inside tasks/")
        task = task_files.load(file, root)
        if task["id"] != e["id"]:
            raise ValueError(f"manifest id disagrees with {e['file']}")
        if "evaluation" in task and task["evaluation"] != {k: v for k, v in e.items() if k not in ("id", "file")}:
            raise ValueError(f"{e['id']}: task evaluation metadata differs from manifest")
        fingerprints[e["file"]] = hashlib.sha256(file.read_bytes()).hexdigest()
    source = path.resolve()
    return {**data, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "task_sha256": fingerprints,
            "source_path": source.relative_to(root).as_posix() if source.is_relative_to(root) else None}
