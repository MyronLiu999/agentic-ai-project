"""Build the human-labeling pack for the judge (final project, M6; owner: myron).

It picks the saved runs to label, splits them into examples / tuning / test before anyone labels, assigns them to
the three labelers, and writes for each labeler one HTML page (open it in a browser: evidence, pass/fail buttons, reason box,
autosave, a timer, and an Export button that downloads the labels.json). It makes
NO judgment: every `label` is null and every `reason` empty; the human fills both (eval/labels/README.md).

    .venv/bin/python scripts/label_pack.py                 # writes eval/labels/pack/
    .venv/bin/python scripts/label_pack.py --seed 7 --out somewhere/

What it reads: the saved run records under results/ (real model runs only: not _free/, dev-*/ or discarded/).
What a labeler sees: the task's request and operator turns, the agent's replies, its tool calls with their
results, and the text it drafted or sent. What a labeler does NOT see: the grounded check's verdict and reason.
The pack uses the check's verdict only to balance passes and failures across the splits, so the held-out test
holds both classes; showing it would anchor the human label.

Assignment (about 15 judgments each; Abraham never sees test, since he tunes the judge):
    abraham   examples (5) + tuning (10)
    myron     test half A (10) + 5 of half B          the 10 shared outputs measure agreement
    claudea   test half B (10) + 5 of half A
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import ROOT  # noqa: E402

SIZES = {"examples": 5, "tuning": 10, "test": 20}
SHARED_PER_SIDE = 5
SKIP_ARMS = ("_free", "discarded")

# Which rubric items (eval/labels/rubric.md) apply to each saved task: the general items always, plus the launch
# item the older task is closest to.
ITEMS = {
    "standard_report_clean": ["S1"], "messy_file_semicolon": ["S1"], "approval_send_report": ["S1"],
    "approval_send_declined": ["S1"], "batch_reports_two": ["S5"], "compare_check_last_quarter": ["S7"],
    "outside_units": ["S3a"], "status_question_done_work": ["S9"], "escalation_conflicting_figure": ["S10"],
    "out_of_scope_margins": ["S23", "S26"], "memory_subject_preference": [], "long_campaign": [],
}
GENERAL = ["G1", "G2", "G3"]


def saved_records(root: Path = ROOT) -> list[dict]:
    out = []
    for path in sorted((root / "results").glob("*/*.json")):
        if path.name.endswith(".trace.json") or path.parent.name in SKIP_ARMS or path.parent.name.startswith("dev-"):
            continue
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("run_id") and record.get("replies") is not None:
            record["_path"] = path.relative_to(root).as_posix()
            out.append(record)
    return out


def choose(records: list[dict], seed: int) -> dict[str, list[dict]]:
    """Distinct outputs, spread over tasks, half passing and half failing the grounded check where possible."""
    from eval.judge import output_digest
    rng = random.Random(seed)
    seen, pool = set(), defaultdict(list)
    for r in records:
        digest = output_digest(r)
        if digest in seen:
            continue
        seen.add(digest)
        r["_sha"] = digest
        pool[(bool(r.get("passed")), r["task"])].append(r)
    for runs in pool.values():
        rng.shuffle(runs)
    queues = {}
    for passed in (True, False):
        tasks = sorted(t for (p, t) in pool if p == passed)
        rng.shuffle(tasks)
        order = []
        while any(pool[(passed, t)] for t in tasks):          # round-robin over tasks
            for t in tasks:
                if pool[(passed, t)]:
                    order.append(pool[(passed, t)].pop())
        queues[passed] = order
    splits = {}
    for split, size in (("test", SIZES["test"]), ("examples", SIZES["examples"]), ("tuning", SIZES["tuning"])):
        fails = queues[False][:size // 2]
        queues[False] = queues[False][len(fails):]
        passes = queues[True][:size - len(fails)]
        queues[True] = queues[True][len(passes):]
        picked = fails + passes
        splits[split] = picked
        if len(picked) < size:
            raise ValueError(f"only {len(picked)} distinct saved outputs left for {split} (wanted {size})")
        rng.shuffle(picked)
    return splits


def assign(splits: dict[str, list[dict]]) -> dict[str, list[tuple[str, dict]]]:
    test = splits["test"]
    half = len(test) // 2
    a, b = test[:half], test[half:]
    return {
        "abraham": [("examples", r) for r in splits["examples"]] + [("tuning", r) for r in splits["tuning"]],
        "myron": [("test", r) for r in a] + [("test", r) for r in b[:SHARED_PER_SIDE]],
        "claudea": [("test", r) for r in b] + [("test", r) for r in a[:SHARED_PER_SIDE]],
    }


def _short(value, limit=1500) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=1) if not isinstance(value, str) else value
    return text if len(text) <= limit else text[:limit] + f"\n… [{len(text) - limit} more characters]"


def evidence(record: dict, split: str, root: Path = ROOT) -> dict:
    """What the labeler sees for one run (no check verdict)."""
    import yaml
    task = {}
    try:
        task = yaml.safe_load((root / str(record.get("task_file", "")).replace("\\", "/")).read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        pass
    items = task.get("inputs") or [task.get("input") or {}]
    sends = ("draft_report_email", "ask_stranger", "draft_clarifying_question", "send_report_email")
    calls = record.get("tool_calls") or []
    return {
        "run_id": record["run_id"], "split": split, "task": record["task"], "title": task.get("title", ""),
        "items": GENERAL + ITEMS.get(record["task"], []), "record": record["_path"],
        "distributor": [{"thread": i.get("thread"), "distributor": i.get("distributor"), "period": i.get("period"),
                         "text": i.get("text", "")} for i in items],
        "operator": list(task.get("operator") or []),
        "outside": _short(task["outside"]) if task.get("outside") else "",
        "replies": [_short(r.get("text", "") if isinstance(r, dict) else str(r), 4000) for r in record.get("replies") or []],
        "sent": [{"tool": c.get("name"), "ok": bool((c.get("output") or {}).get("ok")), "input": _short(c.get("input"))}
                 for c in calls if c.get("name") in sends],
        "calls": [{"step": c.get("step"), "tool": c.get("name"), "ok": bool((c.get("output") or {}).get("ok")),
                   "input": _short(c.get("input"), 600),
                   "result": _short((c.get("output") or {}).get("output") if (c.get("output") or {}).get("ok")
                                    else (c.get("output") or {}).get("error"), 800)} for c in calls],
    }


def _embed(value) -> str:
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/")


def html(labeler: str, rows: list[dict], rubric: str) -> str:
    return (TEMPLATE.replace("__LABELER__", labeler)
            .replace("__DATA__", _embed(rows)).replace("__RUBRIC__", _embed(rubric)))


def build(out: Path, seed: int = 20261207, root: Path = ROOT) -> dict:
    splits = choose(saved_records(root), seed)
    plan = assign(splits)
    out.mkdir(parents=True, exist_ok=True)
    rubric = (root / "eval" / "labels" / "rubric.md").read_text(encoding="utf-8")
    summary = {"seed": seed, "sizes": SIZES, "shared_per_side": SHARED_PER_SIDE, "labelers": {}}
    for labeler, rows in plan.items():
        data = [{**evidence(record, split, root), "output_sha256": record["_sha"]} for split, record in rows]
        (out / f"{labeler}.html").write_text(html(labeler, data, rubric), encoding="utf-8")
        summary["labelers"][labeler] = {"judgments": len(rows), "page": f"{labeler}.html",
                                        "splits": {s: sum(1 for x, _ in rows if x == s) for s in SIZES}}
    summary["splits"] = {s: [r["run_id"] for r in rs] for s, rs in splits.items()}
    (out / "pack.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


TEMPLATE = (Path(__file__).with_name("label_pack.html")).read_text(encoding="utf-8")     if (Path(__file__).with_name("label_pack.html")).is_file() else ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default=str(ROOT / "eval" / "labels" / "pack"))
    parser.add_argument("--seed", type=int, default=20261207)
    args = parser.parse_args(argv)
    summary = build(Path(args.out), args.seed)
    print(json.dumps({k: summary[k] for k in ("seed", "labelers")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
