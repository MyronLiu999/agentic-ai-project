"""Replay a recorded session from its model and tool results (final project, Part 3 task 7; owner: claudea, C7).

The game day finds a fault's cause two ways (slides 46-47):
  1. re-execution from a checkpoint, which calls the model again: a console session served with `make serve`
     (its state/ survives) carries on with /resume <n>, or a crashed run with its next operator turn; a run.py run
     re-runs from its task file. That reproduces a fault in the environment (data, a tool, a switch, a release).
  2. replay from the recorded results, here: the model's replies come back from the dev trace in order (the trace
     keeps each reply's content, model_call `content`), and with --tools recorded each tool returns what it
     returned then. No model is called and nothing is spent. That reproduces what the agent did with what it saw,
     and isolates whether the cause is in our code (the same replies reach a different end) or in the world.

    python -m observability replay TRACE.jsonl --task tasks/x.yaml [--tools recorded|live] [--arm NAME]

The replay runs as a free run (results/_free/<arm>/), with its own sandbox seeded from the task, its own trace
and spans. It reports where the replay diverged: the first model call whose recorded reply asked for a tool the
replayed run did not offer, or a run that needed more replies than were recorded.

Limits: a recorded tool error is replayed as an exception with the recorded message (the registry turns it into
its own error envelope, so its fields may differ from the original's); a trace written before model_call lines
carried `content` cannot be replayed this way (say so in the postmortem and use re-execution).
"""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
from unittest import mock

from harness.client import Usage

TRACE_ENV = "OPS_REPLAY_TRACE"


def recorded(trace_path) -> dict:
    from harness.trace import read_trace
    lines = read_trace(Path(trace_path))
    models = [l for l in lines if l.get("type") == "model_call"]
    tools = [l for l in lines if l.get("type") == "tool_call"]
    return {"models": models, "tools": tools, "replayable": all(isinstance(m.get("content"), list) for m in models)}


class FromTrace:
    """A backend that answers each model call with the next recorded reply."""
    name, free = "replay", True
    calls = 0
    diverged: list = []

    def __init__(self, settings=None):
        self.rec = recorded(os.environ[TRACE_ENV])["models"]
        FromTrace.calls = 0
        FromTrace.diverged = []

    def create(self, *, system, messages, tools):
        n = FromTrace.calls
        FromTrace.calls += 1
        if n >= len(self.rec):
            FromTrace.diverged.append({"call": n + 1, "why": "the replayed run asked for more model calls than were recorded"})
            return [{"type": "text", "text": "Replay exhausted."}], "end_turn", "replay", Usage(0, 0)
        line = self.rec[n]
        offered = {t.get("name") for t in tools or []}
        asked = [b.get("name") for b in line["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]
        missing = [a for a in asked if a not in offered]
        if missing:
            FromTrace.diverged.append({"call": n + 1, "why": f"recorded reply asks for {missing}, not offered now"})
        usage = line.get("usage") or {}
        stop = line.get("stop_reason") or ("tool_use" if asked else "end_turn")
        return (line["content"], stop, f"replay:{line.get('model')}",
                Usage(int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)))


@contextlib.contextmanager
def recorded_tools(tool_lines: list[dict]):
    """Every tool returns, in order per tool name, what it returned in the recording."""
    queues: dict[str, list] = {}
    for line in tool_lines:
        if line.get("outcome") in ("ok", "journal"):
            queues.setdefault(line.get("name"), []).append(line.get("output"))
    from mcp_server import client as mcp_client
    real = mcp_client.remote

    def remote(name, request_id, writes=False):
        def fn(**_kwargs):
            queue = queues.get(name) or []
            if not queue:
                FromTrace.diverged.append({"tool": name, "why": "the replayed run called a tool the recording has no "
                                                               "(further) result for"})
                raise RuntimeError(f"replay: no recorded result left for {name}")
            envelope = queue.pop(0)
            if isinstance(envelope, dict) and "ok" in envelope:
                if not envelope.get("ok"):
                    raise RuntimeError(((envelope.get("error") or {}).get("message")) or "recorded error")
                return envelope.get("output")
            return envelope
        return fn
    with mock.patch.object(mcp_client, "remote", remote):
        yield
    _ = real


def _steps(lines: list[dict]) -> list[tuple]:
    keep = ("model_call", "tool_call", "critique", "escalation", "end")
    out = []
    for l in lines:
        t = l.get("type")
        if t not in keep:
            continue
        if t == "tool_call":
            out.append((t, l.get("name"), l.get("outcome") or l.get("rejected_by") or ("error" if l.get("is_error") else "ok")))
        elif t == "model_call":
            out.append((t, l.get("purpose")))
        elif t == "end":
            out.append((t, l.get("terminal_reason")))
        else:
            out.append((t, l.get("verdict") or l.get("signal")))
    return out


def first_difference(rec: dict, record: dict) -> dict | None:
    """The first step where the replay differs from the recording: its index, the recorded and replayed step,
    and the last step both share."""
    from harness.trace import read_trace
    original = _steps(read_trace(Path(os.environ[TRACE_ENV])))
    trace = next(Path(p) for p in _trace_candidates(record))
    replayed = _steps(read_trace(trace))
    for n, (a, b) in enumerate(zip(original, replayed)):
        if a != b:
            return {"step": n + 1, "recorded": a, "replayed": b, "last_shared": original[n - 1] if n else None}
    if len(original) != len(replayed):
        n = min(len(original), len(replayed))
        return {"step": n + 1, "recorded": original[n] if n < len(original) else None,
                "replayed": replayed[n] if n < len(replayed) else None, "last_shared": original[n - 1] if n else None}
    return None


def _trace_candidates(record):
    from harness import records
    for folder in (records.arm_dir(record["arm"], free=True), records.arm_dir(record["arm"])):
        p = Path(folder) / f"{record['run_id']}.trace.jsonl"
        if p.exists():
            yield p


def _recorded_overrides(trace_path) -> list[str]:
    """The recorded run's switch settings, as run.py --set overrides, for the switches the file still has."""
    from harness import ROOT
    from harness import switches as switch_file
    from harness.trace import read_trace
    start = next((l for l in read_trace(Path(trace_path)) if l.get("type") == "run_start"), {})
    current = switch_file.apply(switch_file.load(ROOT / "switches.yaml"), None)
    out = []
    for name, value in (start.get("switches") or {}).items():
        if name in current and current[name] != value:
            out.append(f"{name}={value}")
    return out


def run(trace_path, task_file, *, tools: str = "live", arm: str = "replay") -> dict:
    from harness import runner
    rec = recorded(trace_path)
    if not rec["replayable"]:
        return {"replayed": False, "why": "the trace's model_call lines do not carry content; use re-execution"}
    os.environ[TRACE_ENV] = str(Path(trace_path).resolve())
    overrides = _recorded_overrides(trace_path)
    ctx = recorded_tools(rec["tools"]) if tools == "recorded" else contextlib.nullcontext()
    with ctx:
        out = runner.run_arm([str(task_file)], arm, 1, overrides=overrides or None,
                             backend="observability.replay:FromTrace", log=lambda *_: None)
    if not out:      # run_arm skips a task the arm already holds (game day round 2: an IndexError here)
        return {"replayed": False, "why": f"arm {arm!r} already holds a run of this task, so nothing was replayed; "
                                          "pass a new --arm for each replay"}
    record = out[-1]
    first = first_difference(rec, record)
    return {"replayed": True, "first_difference": first, "run_id": record["run_id"], "passed": record["passed"], "end_reason": record["end_reason"],
            "model_calls_recorded": len(rec["models"]), "model_calls_replayed": FromTrace.calls,
            "diverged": FromTrace.diverged, "tools": tools, "overrides": overrides,
            "check": (record.get("check") or {}).get("reason")}


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m observability.replay")
    ap.add_argument("trace")
    ap.add_argument("--task", required=True)
    ap.add_argument("--tools", choices=["live", "recorded"], default="live")
    ap.add_argument("--arm", default="replay")
    a = ap.parse_args(argv)
    from observability import replay as module      # run in the module the runner imports, not in __main__
    print(json.dumps(module.run(a.trace, a.task, tools=a.tools, arm=a.arm), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
