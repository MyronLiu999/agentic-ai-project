"""One spend cap per session (final project, Part 3 task 3; owner: claudea, C2).

    before_call(session_id, reserved_tokens)   raises SpendCapped when the session has reached its cap
    record(session_id, response, purpose)      add one model call's tokens and price to the session
    used(session_id) -> dict                   what the session has spent so far
    summary() -> dict                          cost P50/P99, the count above the ceiling, the capped sessions

Every model call the system makes on a session's behalf goes through agent/context.create (the loop, the
plan, the router, the workflows' drafting and the critique), so that is where it is counted: a second agent
or a resumed approval is counted in the session it belongs to, because the count is keyed by session, not by
process. The count lives in state/ops.sqlite3, so a restart (`make serve`) carries it on; the metered client's
own totals start again at zero with each process.

The ceiling comes from our own records (2026-12-09, 246 run records in results/ on gpt-4o-mini, one session
each): cost per session P50 $0.000877, P99 $0.023543, max $0.029428; tokens P50 6,649, P99 170,303. The
ceiling is the P99 rounded up (ops.spend_ceiling_usd 0.025, ops.spend_ceiling_tokens 175,000): sessions above it
are counted and alerted on. The enforced cap is twice the ceiling (ops.spend_cap_usd 0.05, ops.spend_cap_tokens
350,000), because the tail above P99 is our legitimate long console session (tasks/sessions/long_campaign.yaml:
155,491 tokens on its scripted model, up to 222,624 live); a cap at the P99 itself stopped it. settings.yaml's
session_token_ceiling (400,000) stays the harness's backstop above both.

A tripped cap is its own result, not an exception: SpendCapped is a control stop with the reason
"spend_capped", which every caller of the model already ends cleanly on (the loop, the plan, the service), so
the run ends with end reason spend_capped, its state checkpointed.
"""

from __future__ import annotations

import math

from agent.stop import ControlStopped
from observability import store

END_REASON = "spend_capped"
DEFAULT_CEILING_USD = 0.025
DEFAULT_CEILING_TOKENS = 175_000
DEFAULT_CAP_USD = 0.05
DEFAULT_CAP_TOKENS = 350_000


class SpendCapped(ControlStopped):
    """The session reached its cap: a control stop whose reason is spend_capped."""

    def __init__(self, session_id: str, spent: dict, cap: dict):
        super().__init__(END_REASON)
        self.session_id, self.spent, self.cap = session_id, spent, cap

    def __str__(self):
        return (f"session {self.session_id} reached its spend cap: ${self.spent['cost_usd']:.4f} of "
                f"${self.cap['usd']}, {self.spent['tokens']:,} of {self.cap['tokens']:,} tokens")


def caps() -> dict:
    """The enforced cap and the ceiling below it, from switches.yaml's ops group."""
    from harness import runtime
    return {"usd": float(runtime.switch("ops.spend_cap_usd", DEFAULT_CAP_USD)),
            "tokens": int(runtime.switch("ops.spend_cap_tokens", DEFAULT_CAP_TOKENS)),
            "ceiling_usd": float(runtime.switch("ops.spend_ceiling_usd", DEFAULT_CEILING_USD)),
            "ceiling_tokens": int(runtime.switch("ops.spend_ceiling_tokens", DEFAULT_CEILING_TOKENS))}


def session_key(session_id: str | None) -> str:
    """In a run.py run every session ID belongs to the run: the run's ID is the session."""
    from harness import runtime
    run = runtime.current_run()
    if run is not None:
        return run.run_id
    return str(session_id or runtime.current_session() or "default")


def used(session_id: str | None) -> dict:
    sid = session_key(session_id)
    with store.connect() as conn:
        row = conn.execute("SELECT * FROM session_spend WHERE session_id = ?", (sid,)).fetchone()
    if not row:
        return {"session_id": sid, "calls": 0, "tokens": 0, "cost_usd": 0.0, "unpriced_calls": 0, "capped_at": None}
    return dict(row)


def before_call(session_id: str | None, reserved_tokens: int = 0) -> None:
    """Refuse the call before it is made once the session is at its cap (cost, or tokens for unpriced calls)."""
    spent = used(session_id)
    cap = caps()
    over = spent["cost_usd"] >= cap["usd"] or spent["tokens"] + max(0, int(reserved_tokens or 0)) > cap["tokens"]
    if not over:
        return
    sid = spent["session_id"]
    with store.connect() as conn:
        conn.execute("UPDATE session_spend SET capped_at = COALESCE(capped_at, ?) WHERE session_id = ?",
                     (store.now(), sid))
        if not conn.total_changes:
            conn.execute("INSERT INTO session_spend (session_id, calls, tokens, cost_usd, unpriced_calls, capped_at, "
                         "first_at, updated_at) VALUES (?, 0, 0, 0, 0, ?, ?, ?)", (sid, store.now(), store.now(),
                                                                                  store.now()))
    _trace_cap(sid, spent, cap)
    raise SpendCapped(sid, spent, cap)


def _trace_cap(sid, spent, cap):
    try:
        from harness import runtime
        runtime.trace().event("spend_cap_reached", spent_usd=round(spent["cost_usd"], 6), spent_tokens=spent["tokens"],
                              cap_usd=cap["usd"], cap_tokens=cap["tokens"], spend_session=sid)
    except Exception:
        pass


def record(session_id: str | None, response, purpose: str | None = None) -> dict:
    """Add one finished model call to its session."""
    sid = session_key(session_id)
    tokens = int(getattr(getattr(response, "usage", None), "total_tokens", 0) or 0)
    cost = getattr(response, "cost_usd", None)
    model = getattr(response, "model", None)
    now = store.now()
    try:
        from agent import runs
        run_key = runs.current_key(session_id)
    except Exception:
        run_key = None
    with store.connect() as conn:
        conn.execute("INSERT INTO spend_calls (session_id, run_key, purpose, model, tokens, cost_usd, at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)", (sid, run_key, purpose, model, tokens, cost, now))
        conn.execute(
            "INSERT INTO session_spend (session_id, calls, tokens, cost_usd, unpriced_calls, first_at, updated_at) "
            "VALUES (?, 1, ?, ?, ?, ?, ?) ON CONFLICT(session_id) DO UPDATE SET calls = calls + 1, "
            "tokens = tokens + excluded.tokens, cost_usd = cost_usd + excluded.cost_usd, "
            "unpriced_calls = unpriced_calls + excluded.unpriced_calls, updated_at = excluded.updated_at",
            (sid, tokens, float(cost or 0.0), 0 if cost is not None else 1, now, now))
    return used(sid)


def sessions() -> list[dict]:
    with store.connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM session_spend ORDER BY first_at")]


def percentile(values: list[float], p: float):
    """The nearest-rank percentile (no interpolation): the value at rank ceil(p * n)."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(p * len(ordered)) - 1))]


def summary(rows: list[dict] | None = None, cap: dict | None = None) -> dict:
    rows = sessions() if rows is None else rows
    cap = cap or {"usd": DEFAULT_CAP_USD, "tokens": DEFAULT_CAP_TOKENS,
                  "ceiling_usd": DEFAULT_CEILING_USD, "ceiling_tokens": DEFAULT_CEILING_TOKENS}
    costs = [r["cost_usd"] for r in rows]
    tokens = [r["tokens"] for r in rows]
    return {
        "sessions": len(rows),
        "cost_p50_usd": percentile(costs, 0.5), "cost_p99_usd": percentile(costs, 0.99),
        "tokens_p50": percentile(tokens, 0.5), "tokens_p99": percentile(tokens, 0.99),
        "above_ceiling": sum(1 for r in rows if r["cost_usd"] > cap["ceiling_usd"]
                             or r["tokens"] > cap["ceiling_tokens"]),
        "capped": sum(1 for r in rows if r.get("capped_at")),
        "cap": cap,
    }

