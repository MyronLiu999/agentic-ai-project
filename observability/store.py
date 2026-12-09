"""The durable operations file: state/ops.sqlite3 (claudea, final C2/C4).

It is not the sandbox and not the control file: no seed, `make app` or `make seed` resets it, so a session's
spend, an engaged kill switch and the release history survive a restart and a sandbox reset. A run.py run
has a state folder of its own (state/runs/...), so each run's spend is its own.
"""

from __future__ import annotations

import contextlib
import sqlite3

from harness.paths import state_dir

FILENAME = "ops.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS kill_switch (
    id INTEGER PRIMARY KEY AUTOINCREMENT, engaged INTEGER NOT NULL, who TEXT NOT NULL, reason TEXT NOT NULL,
    at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS session_spend (
    session_id TEXT PRIMARY KEY, calls INTEGER NOT NULL, tokens INTEGER NOT NULL, cost_usd REAL NOT NULL,
    unpriced_calls INTEGER NOT NULL, capped_at TEXT, first_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS spend_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, run_key TEXT, purpose TEXT, model TEXT,
    tokens INTEGER NOT NULL, cost_usd REAL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS releases (
    id TEXT PRIMARY KEY, first_seen TEXT NOT NULL, commit_sha TEXT, files INTEGER NOT NULL,
    manifest_json TEXT NOT NULL, kept_files INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS release_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, from_release TEXT, to_release TEXT,
    who TEXT, at TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS span_cursor (
    trace_path TEXT PRIMARY KEY, lines INTEGER NOT NULL, kept INTEGER NOT NULL, parent_span TEXT,
    carry_json TEXT);
"""


def path():
    return state_dir() / FILENAME


@contextlib.contextmanager
def connect():
    path().parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path(), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        with conn:
            yield conn
    finally:
        conn.close()


def now() -> str:
    from harness.trace import now as trace_now
    return trace_now()
