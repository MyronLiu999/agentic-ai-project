"""The kill switch (final project, Part 3 task 4; owner: claudea, C4).

    engage(who, reason)    the operator pulls it: from `python -m observability kill on`, or the app's /ops page
    release(who, reason)   put it back
    engaged() -> dict|None the latest engaged row, or None

It lives outside the agent: in state/ops.sqlite3, which no tool reads or writes and no seed resets, set by a
command or a page the agent has no tool for. While it is engaged:
  - the policy hook refuses every tool call first, before the stop flag, with its own result: error type
    "killed" (kind permanent, retry false), outcome "denied". The registry never retries a denied call.
  - the model-call path (agent/context.create) raises before any further model call, so the run ends with
    its own end reason, "killed", rather than giving the model another turn to try the call again.
Nothing is undone by it: completed writes stay, and a run it ends is checkpointed like a stop.

Where it lives: the top state folder, the nearest folder named "state" at or above the current state folder
(state/ for the app; run.py's runs work in state/runs/... beneath it). So one pull stops the app and every run.py
sweep on the same machine.
"""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

from observability import store

ERROR_TYPE = "killed"
END_REASON = "killed"


def engage(who: str, reason: str = "") -> dict:
    return _set(True, who, reason)


def release(who: str, reason: str = "") -> dict:
    return _set(False, who, reason)


def top_dir() -> Path:
    from harness.paths import state_dir
    here = state_dir()
    for folder in (here, *here.parents):
        if folder.name == "state":
            return folder
    return here


@contextlib.contextmanager
def _connect():
    folder = top_dir()
    folder.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(folder / store.FILENAME, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(store.SCHEMA)
        with conn:
            yield conn
    finally:
        conn.close()


def _set(on: bool, who: str, reason: str) -> dict:
    if not str(who or "").strip():
        raise ValueError("say who is pulling the kill switch (--by NAME)")
    at = store.now()
    with _connect() as conn:
        conn.execute("INSERT INTO kill_switch (engaged, who, reason, at) VALUES (?, ?, ?, ?)",
                     (1 if on else 0, who.strip(), reason or "", at))
    return {"engaged": on, "who": who.strip(), "reason": reason or "", "at": at}


def engaged() -> dict | None:
    """The engaged row, or None. Any failure to read it reads as engaged: the switch fails closed."""
    try:
        with _connect() as conn:
            row = conn.execute("SELECT * FROM kill_switch ORDER BY id DESC LIMIT 1").fetchone()
    except Exception as exc:                       # an unreadable switch must not let calls through
        return {"engaged": 1, "who": "system", "reason": f"kill switch unreadable: {type(exc).__name__}", "at": ""}
    return dict(row) if row and row["engaged"] else None


def log() -> list[dict]:
    with _connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM kill_switch ORDER BY id")]


def check_model_call() -> None:
    """Called before every model call; ends the run (as a control stop with its own reason) when engaged."""
    if engaged():
        from agent.stop import ControlStopped
        raise ControlStopped(END_REASON)
