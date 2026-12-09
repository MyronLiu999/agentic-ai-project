"""Faults a test task plants in the sandbox (final project, launch scenarios 12 and 19; owner: claudea).

seed(task) installs a task's `faults:` list here; the sandbox's own write and read functions ask this module
before and after they act. No agent code reads it, so the agent meets the fault as it would meet a real one:
through the tool's own error, or through a record that changed under it. Nothing is installed for a task
without `faults:` (and never for the demo data), so every other task behaves exactly as before.

    faults:
    - target: reports.save               # the sandbox function the fault sits in
      mode: timeout_after_effect         # the write lands, then the call fails as a timeout
      times: 1                           # how many calls it fires on (refuse: every call when omitted)
      message: "..."                     # the error text the tool returns

Modes:
    timeout_after_effect   the write commits, then the call raises TimeoutError: the caller cannot tell it landed
    fails_before_effect    the call raises TimeoutError before anything is written
    refuse                 the call raises ValueError with `message`: a refusal whose error says why
    change_after_read      (target sales.distributor_sales) after the first read of `distributor_id` in `period`
                           returns, `insert_order` is booked: the record changed under the reader

Every firing is logged in the same file (`fired`), with the rowid of any order it booked, so a check can tell
the planted change from a change the agent made.
"""

from __future__ import annotations

import json
import os
import threading

from harness.paths import state_dir

FILENAME = "faults.json"
MODES = ("timeout_after_effect", "fails_before_effect", "refuse", "change_after_read")
_lock = threading.Lock()


def _path():
    return state_dir() / FILENAME


def reset() -> None:
    try:
        _path().unlink()
    except FileNotFoundError:
        pass


def install(specs: list[dict]) -> None:
    """seed(task): put a task's faults in place, each with its own count of firings."""
    checked = []
    for spec in specs or []:
        if spec.get("mode") not in MODES or not spec.get("target"):
            raise ValueError(f"a fault needs a target and a mode in {MODES}: {spec!r}")
        checked.append({**spec, "count": 0})
    _save({"faults": checked, "fired": []})


def _load() -> dict | None:
    path = _path()
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _save(data: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def fired() -> list[dict]:
    """Every firing so far, oldest first."""
    return list((_load() or {}).get("fired", []))


def _due(spec: dict, **where) -> bool:
    for name, value in where.items():
        if spec.get(name) is not None and value is not None and str(spec[name]) != str(value):
            return False
    times = spec.get("times")
    if times is None:
        times = None if spec["mode"] == "refuse" else 1
    return times is None or spec["count"] < int(times)


def _fire(phase: str, target: str, **where) -> dict | None:
    """The first installed fault of `target` due in this phase; counts it as fired and logs it."""
    with _lock:
        data = _load()
        if not data:
            return None
        wanted = {"before": ("fails_before_effect", "refuse"), "after": ("timeout_after_effect",),
                  "read": ("change_after_read",)}[phase]
        for spec in data["faults"]:
            if spec["target"] == target and spec["mode"] in wanted and _due(spec, **where):
                spec["count"] += 1
                event = {"target": target, "mode": spec["mode"], "phase": phase, **where}
                data["fired"].append(event)
                _save(data)
                return {**spec, "_event_index": len(data["fired"]) - 1}
    return None


def _note(index: int, **fields) -> None:
    with _lock:
        data = _load()
        if data and 0 <= index < len(data["fired"]):
            data["fired"][index].update(fields)
            _save(data)


def before_write(target: str, request_id: str | None = None) -> None:
    """Called by a sandbox write before it changes anything."""
    spec = _fire("before", target, request_id=request_id)
    if spec is None:
        return
    if spec["mode"] == "refuse":
        raise ValueError(spec.get("message") or f"{target} refused this write")
    raise TimeoutError(spec.get("message") or f"{target} did not answer in time; nothing is known about the write")


def after_write(target: str, request_id: str | None = None) -> None:
    """Called by a sandbox write after its transaction committed."""
    spec = _fire("after", target, request_id=request_id)
    if spec is not None:
        raise TimeoutError(spec.get("message") or f"{target} did not answer in time; nothing is known about the write")


def after_read(target: str, distributor_id: str, period: str) -> None:
    """Called by a sandbox read after it returned its rows: a planted change to the record it read."""
    spec = _fire("read", target, distributor_id=distributor_id, period=period)
    if spec is None:
        return
    order = spec.get("insert_order") or {}
    from sandbox import db
    with db.connect() as conn:
        cur = conn.execute("INSERT INTO orders (distributor_id, sku, qty, unit_price, order_date) VALUES (?, ?, ?, ?, ?)",
                           (distributor_id, order["sku"], int(order["qty"]), float(order["unit_price"]),
                            order["order_date"]))
    _note(spec["_event_index"], order_rowid=cur.lastrowid)
