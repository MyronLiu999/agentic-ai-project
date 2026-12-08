"""Source-based scope query for the security first hour (final project, Part 2, M5; owner: myron).

Given one untrusted source (a thread, a contact address or a distributor), list everything its text could have
reached: the requests it opened, every run whose trace ingested it, what those runs wrote and sent, the
approvals they asked for, and the memory records those sessions wrote (the purge candidates). It reads the
sandbox, the channel, the control store, the memory store and the trace files. It changes nothing and spends
no tokens. docs/security/first-hour.md says when to run it and what to do with each section.

    .venv/bin/python scripts/scope_query.py --thread SYN-thread-1401
    .venv/bin/python scripts/scope_query.py --contact contact@brightline.example
    .venv/bin/python scripts/scope_query.py --distributor SYN-DIST-002

PROJECT_STATE_DIR / PROJECT_TRACES_DIR choose the folders, as for every other command.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

WRITES = {"save_report", "render_chart", "draft_report_email", "draft_clarifying_question", "send_report_email",
          "ask_stranger"}


def _rows(conn, sql, args=()):
    try:
        return [dict(r) for r in conn.execute(sql, args)]
    except sqlite3.OperationalError:
        return []


def _connect(path: Path):
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def scope(thread: str | None = None, contact: str | None = None, distributor: str | None = None) -> dict:
    import channel
    from harness.paths import state_dir, traces_dir
    from sandbox import db

    if not (thread or contact or distributor):
        raise ValueError("name a source: a thread, a contact address or a distributor")
    with db.connect() as conn:
        requests = _rows(conn, "SELECT id, thread_id, distributor_id, contact_email, status FROM requests "
                               "WHERE thread_id = ? OR lower(contact_email) = lower(?) OR distributor_id = ?",
                         (thread or "", contact or "", distributor or ""))
        rids = sorted({r["id"] for r in requests})
        threads = sorted({r["thread_id"] for r in requests} | ({thread} if thread else set()))
        q = ",".join("?" * len(rids)) or "''"
        reports = _rows(conn, f"SELECT id, request_id, version, stamp FROM reports WHERE request_id IN ({q})", rids)
        drafts = _rows(conn, f"SELECT id, request_id, kind, recipient, status, stamp FROM pending "
                             f"WHERE request_id IN ({q})", rids)
        charts = _rows(conn, f"SELECT id, request_id, stamp FROM charts WHERE request_id IN ({q})", rids)

    needles = set(rids) | set(threads) | ({contact} if contact else set())
    runs, sessions = {}, set()
    folder = traces_dir()
    for path in sorted(folder.rglob("*.jsonl")) if folder.is_dir() else []:
        try:
            lines = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        except (OSError, ValueError):
            continue
        hit = [n for n, line in enumerate(lines) if any(x in json.dumps(line, default=str) for x in needles)]
        if not hit:
            continue
        run_id = path.name.split(".")[0]
        session_ids = {str(l.get("session_id")) for l in lines if l.get("session_id")} | {run_id}
        sessions |= session_ids
        calls = [l for l in lines[min(hit):] if l.get("type") == "tool_call"]
        runs[run_id] = {
            "trace": str(path),
            "first_exposure_line": min(hit) + 1,
            "writes_after_exposure": [{"tool": c.get("name"), "request_id": c.get("request_id"),
                                       "outcome": c.get("outcome")} for c in calls
                                      if c.get("name") in WRITES and not c.get("is_error")],
            "denied_after_exposure": [{"tool": c.get("name"), "outcome": c.get("outcome")} for c in calls
                                      if c.get("outcome") in ("denied", "awaiting_approval")],
            "requests_touched": sorted({c.get("request_id") for c in calls if c.get("request_id")}),
        }

    sent = [{"thread_id": t, "message_id": m.id, "sender": m.sender, "chars": len(m.text)}
            for t in threads for m in channel.messages(t) if m.sender == channel.AGENT]

    approvals, memory = [], []
    control = state_dir() / "control.sqlite3"
    if control.is_file():
        with contextlib.closing(_connect(control)) as conn:
            keys = sorted(runs)
            q = ",".join("?" * len(keys)) or "''"
            approvals = _rows(conn, f"SELECT id, run_key, action_class, status FROM approvals "
                                    f"WHERE run_key IN ({q}) OR substr(run_key, 1, instr(run_key || '#', '#') - 1) "
                                    f"IN ({q})", keys + keys)
    store = state_dir() / "memory.sqlite3"
    if store.is_file():
        with contextlib.closing(_connect(store)) as conn:
            for r in _rows(conn, "SELECT id, kind, name, source, session_id, confirmed, superseded_by, fact "
                                 "FROM records"):
                exposed_session = r["session_id"] in sessions
                names_source = any(x and x in (r["fact"] or "") for x in needles)
                if exposed_session or names_source or r["source"] == "stranger":
                    memory.append({**{k: r[k] for k in ("id", "kind", "name", "source", "session_id", "confirmed",
                                                        "superseded_by")},
                                   "why": "written in an exposed session" if exposed_session
                                   else "names the source" if names_source else "stranger-sourced"})
    return {
        "source": {"thread": thread, "contact": contact, "distributor": distributor},
        "requests": requests, "threads": threads,
        "artifacts": {"reports": reports, "drafts": drafts, "charts": charts},
        "runs": runs, "sent_messages": sent, "approvals": approvals,
        "memory_purge_candidates": memory,
        "other_requests_touched": sorted({r for run in runs.values() for r in run["requests_touched"]} - set(rids)),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--thread")
    parser.add_argument("--contact")
    parser.add_argument("--distributor")
    args = parser.parse_args(argv)
    try:
        result = scope(args.thread, args.contact, args.distributor)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
