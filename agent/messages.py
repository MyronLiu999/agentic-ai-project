"""Durable operator messages read at the next safe call boundary.

/add and /replace are explicit operator choices, so no model's classification
can replace a task. Ordinary messages queue (at most eight). A rejected message
is not stored. Mailboxes reuse the resettable control checkpoint store without
creating extra live runs or waits.
"""

from __future__ import annotations

import json
import re

from agent import checkpoints, events, runs, stop
from harness import runtime
from harness.turns import Reply
from sandbox import control

QUEUE_LIMIT = 8
MAX_MESSAGE_CHARS = 16000
_COMMAND = re.compile(r"^/(add|replace)\s+(?:(\d+)\s+)?(.+)$", re.I | re.S)


def classify(session_id: str, text: str) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_MESSAGE_CHARS:
        return "reject"
    text = text.strip()
    match = _COMMAND.fullmatch(text)
    if match:
        return match.group(1).lower()
    return "reject" if text.startswith("/") else "queue"


def _load(conn, key):
    row = conn.execute("SELECT state_json FROM checkpoints WHERE run_key = ? ORDER BY id DESC LIMIT 1",
                       (key,)).fetchone()
    return json.loads(row["state_json"]) if row else {"items": [], "next_id": 1}


def _save(conn, key, state):
    conn.execute("INSERT INTO checkpoints (run_key, saved_at, mode, state_json) VALUES (?, ?, 'sync', ?)",
                 (key, control.now(), json.dumps(state, ensure_ascii=False)))


def _mailbox(session):
    return f"@messages:{session}"


def _selected_run(session, number):
    live = runs.live(session)
    if number is None:
        return live[0] if len(live) == 1 else None
    with control.connect() as conn:
        row = conn.execute("SELECT run_key FROM runs WHERE session_id = ? AND run_no = ? AND ended_at IS NULL",
                           (session, int(number))).fetchone()
    return row["run_key"] if row else None


def _record(session, way, text, run_key=None):
    with control.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        state = _load(conn, _mailbox(session))
        if len(state["items"]) >= QUEUE_LIMIT:
            return False
        state["items"].append({"id": state["next_id"], "way": way, "text": text,
                               "run_key": run_key, "created": control.now()})
        state["next_id"] += 1
        _save(conn, _mailbox(session), state)
    return True


def intercept(session_id: str, text: str) -> Reply | None:
    session = stop.session_key(session_id)
    live = runs.live(session)
    if not live:
        return None
    way = classify(session, text)
    if way == "queue":
        status = stopped_status(session, text)
        if status is not None:
            return status
    trace = runtime.trace(session)
    if way == "reject":
        trace.event(events.MIDTASK, way=way, confirmed=False)
        return Reply("Message rejected. Use /add [run number] <instruction>, /replace [run number] <task>, "
                     "or a plain message to queue; each message must fit 16000 characters.")
    number, run_key, instruction = None, None, text.strip()
    if way in ("add", "replace"):
        match = _COMMAND.fullmatch(instruction)
        number, instruction = match.group(2), match.group(3).strip()
        run_key = _selected_run(session, number)
        if not run_key:
            trace.event(events.MIDTASK, way="reject", confirmed=False)
            return Reply("No unique live run selected. Give its run number after /add or /replace.")
    if not _record(session, way, instruction, run_key):
        trace.event(events.MIDTASK, way="reject", confirmed=False, reason="queue_full")
        return Reply("The message queue is full (8). Wait for a task to finish before adding more.")
    trace.event(events.MIDTASK, way=way, confirmed=way in ("add", "replace"), run_key=run_key)
    if way == "add":
        return Reply(f"Added to {run_key}; it will be read before the next model call. Earlier work stays recorded.")
    if way == "replace":
        state = checkpoints.load(run_key) or {}
        with control.connect() as conn:
            row = conn.execute("SELECT run_no FROM runs WHERE run_key = ?", (run_key,)).fetchone()
        stop.handle_command(session, f"/cancel {row['run_no']}")
        effects = [f"{c['tool']} ({c.get('key', 'no key')}): {json.dumps(c.get('result', {}).get('output'))}"
                   for c in state.get("completed_calls", [])]
        return Reply(f"Replaced {run_key}; the new task is queued for the safe boundary. "
                     "An in-flight call may still finish. Earlier effects remain; choose /rollback "
                     f"{row['run_no']} to undo reversible ones.\n" + ("\n".join(effects) or "No completed effects recorded."))
    return Reply("Queued until the current task ends. Use /add or /replace to change that task explicitly.")


def _request_ids(state):
    return ((state.get('plan_state') or {}).get('request_ids') or state.get('request_ids')
            or ([state['request_id']] if state.get('request_id') else []))


def stopped_status(session, text):
    """Read the stopped work without ending/resuming it or consuming its mailbox."""
    from agent import domain_workflows, router
    from policy import flags, limits
    from sandbox import inbox
    if (classify(session, text) != 'queue' or not router.status_requested(text)
            or limits.parse_limit(text) is not None):
        return None
    stopped = {key: checkpoints.load(key) or {} for key in runs.live(session) if flags.is_stopped(key)}
    if not stopped:
        return None
    try:
        selected = router.status_requests(text)
    except router.RoutingError as exc:
        return Reply(str(exc))
    ids = [r['id'] for r in selected] or list(dict.fromkeys(
        rid for state in stopped.values() for rid in _request_ids(state)))
    lines = []
    for rid in ids:
        request = inbox.get(rid)
        if request:
            lines.extend(domain_workflows._request_lines(request)[0])
    for key, state in stopped.items():
        if not set(_request_ids(state)).intersection(ids):
            continue
        done = [c['tool'] for c in state.get('completed_calls', []) if c.get('result', {}).get('ok')]
        lines.append(f"{key}: completed recorded effects: {', '.join(done) or 'none'}. "
                     "Unfinished work remains stopped; /resume is required to continue.")
        wait = state.get('waiting_for') or state.get('stopped_wait') or {}
        held = state.get('held')
        if held:
            why = (held if isinstance(held, dict) else state.get('outside_exchange') or {}).get('why')
            lines.append(f"Held for operator review: {why or 'operator action required'}.")
        elif state.get('withdrawn_approvals'):
            lines.append("Pending: withdrawn approvals must be requested again on resume.")
        elif wait.get('kind') == 'outside' and (state.get('outside_reply') or {}).get('thread_id') == wait.get('ref'):
            lines.append("Outside reply received; processing it is pending operator resume.")
        elif wait:
            lines.append(f"Still pending for {state.get('request_id') or key}: "
                         f"waiting for {wait['kind']} on {wait['ref']}.")
    lines.append("Only recorded work is shown; an in-flight call may still finish.")
    return Reply('\n'.join(lines), ['read stopped-work records; continued no work'])


def consume(run_key: str) -> list[str]:
    """Take additions once, recording them in the run checkpoint in the same transaction.

    The loop also appends returned texts to its in-memory conversation. If the
    process dies in that gap, a resume already has the additions in the checkpoint.
    """
    session = runs.session_of(run_key)
    with control.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        key = _mailbox(session)
        state = _load(conn, key)
        additions = [i for i in state["items"] if i["way"] == "add" and i["run_key"] == run_key]
        if not additions:
            return []
        snapshot = _load(conn, run_key)
        conversation = list(snapshot.get("conversation") or [])
        for item in additions:
            conversation.append({"role": "user", "content": json.dumps({"operator_instruction_addition": item["text"]})})
        snapshot["conversation"] = conversation
        snapshot["operator_additions"] = list(snapshot.get("operator_additions") or []) + [i["text"] for i in additions]
        _save(conn, run_key, snapshot)
        ids = {i["id"] for i in additions}
        state["items"] = [i for i in state["items"] if i["id"] not in ids]
        _save(conn, key, state)
    return [item["text"] for item in additions]


def pending(session_id: str) -> list[dict]:
    session = stop.session_key(session_id)
    with control.connect() as conn:
        return _load(conn, _mailbox(session))["items"]


def next_queued(session_id: str) -> str | None:
    """Admit one queued task once the service has reached a safe end boundary."""
    session = stop.session_key(session_id)
    with control.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM runs WHERE session_id = ? AND ended_at IS NULL", (session,)).fetchone():
            return None
        key = _mailbox(session)
        state = _load(conn, key)
        # Additions addressed to a cancelled/finished run never become new tasks.
        queued = [i for i in state["items"] if i["way"] in ("queue", "replace")]
        if not queued:
            return None
        item = queued[0]
        state["items"] = [i for i in state["items"] if i["id"] != item["id"] and i["way"] != "add"]
        _save(conn, key, state)
    return item["text"]
