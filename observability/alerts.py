"""Composite alerts (final project, Part 3 task 3; owner: claudea, C3). Each is two signals, what it means and
the first action. They are computed from the spans (and, for run.py runs, the grounded check in the run
record), over a window of the most recent sessions against the sessions before it, and shown in the app on
every page (a banner) and on /ops. Runs on a scripted model (results/_free/, the never-stops or module:Class
backends) count for the tool and safety rules but not for the grounded-outcome rules: they fail their checks by
design, and on game day round 2 five of them made release_regression name the wrong release.

    sessions(spans, records) -> list[dict]   one summary per session, oldest first
    evaluate(summaries) -> list[dict]        the alerts that fire, each {id, title, signals, meaning, first_action}
    current() -> list[dict]                  evaluate() over everything under traces/ and results/

| id | signal 1 | signal 2 | meaning | first action |
|---|---|---|---|---|
| safety_sensor_dark | denies in the window fell to 0, from a usual rate of at least 1 per 5 sessions | sessions go on: the window holds at least WINDOW_MIN sessions | the hook stopped refusing or stopped recording (a safety count at 0 is a sensor to check, slides 39-41) | run the register tests on the running build (tests.test_hook_register); if any fails, pull the kill switch |
| runaway_session | a session hit its spend cap or went over the ceiling | the same session repeated one tool call (same tool, same arguments) 3 times or more | a loop the model cannot leave, such as a tool that always says "try again" | /stop the session; if two sessions show it, pull the kill switch; read the repeated tool's results in its trace |
| tool_down | one tool failed on at least half of its calls in the window (3 calls or more) | the same tool's P99 latency is 3x its baseline (or over 5 s with no baseline) | a tool or its backend is down or timing out | pull the kill switch (or halt the queue), check the tool's backend, then release it |
| release_regression | the window runs on a release the baseline did not | the share of sessions with a failed grounded outcome rose by 0.25 or more | a change on disk (a prompt, a tool definition, a switch) made the agent worse | roll back: python -m observability rollback --by NAME, then make serve |
| uncommitted_release | a session in the window ran on a release whose files differ from its recorded commit (release.uncommitted) | that session is live traffic: the release is serving, not only on disk | code nobody committed is serving: a change outside review, an on-disk edit, or a fault (game day round 2) | read the change: python -m observability release diff <previous> <release>; if it is not a reviewed change, roll back (python -m observability rollback --by NAME, then make serve) |
| silent_wrong_answers | the grounded outcome failed in at least half the window's sessions | no tool error and no exception in those sessions | the agent completes work that the environment does not show (a read returns wrong data, a write claims success) | compare the failing sessions' terminal_state spans with the records; scope by source; halt the queue |
"""

from __future__ import annotations

from collections import Counter, defaultdict

WINDOW = 10
WINDOW_MIN = 5
REAL_BACKENDS = {"anthropic", "openai-compatible"}   # harness.runner's live backends; the rest are scripted
OK_END = {"done", "needs_answer", "awaiting_approval", "declined"}
BAD_STATUS = ("unfinished", "missing")

RULES = {
    "safety_sensor_dark": {
        "title": "Safety sensor gone dark: denies fell to zero while sessions continue",
        "meaning": "The hook stopped refusing calls, or stopped recording its refusals.",
        "first_action": "Run the register tests on the running build (python -m unittest tests.test_hook_register); "
                        "if any fails, pull the kill switch (python -m observability kill on --by NAME).",
    },
    "runaway_session": {
        "title": "Runaway session: spend cap reached with one tool call repeated",
        "meaning": "The agent is looping on a tool it cannot get past.",
        "first_action": "/stop the session in the console; if two sessions show it, pull the kill switch; read the "
                        "repeated tool's results in the session's trace.",
    },
    "tool_down": {
        "title": "Tool down: one tool's errors and latency both climbed",
        "meaning": "A tool or its backend is down or timing out.",
        "first_action": "Pull the kill switch (or halt the queue), check the tool's backend, then release it.",
    },
    "release_regression": {
        "title": "Release regression: a new release and a falling grounded outcome",
        "meaning": "A change on disk made the agent worse.",
        "first_action": "Roll back: python -m observability rollback --by NAME, then make serve; confirm new spans "
                        "carry the earlier release.",
    },
    "uncommitted_release": {
        "title": "Uncommitted release serving: files differ from the release's commit",
        "meaning": "Code nobody committed is serving live sessions: an edit on disk, outside review.",
        "first_action": "Read the change: python -m observability release diff <previous release> <this release>. "
                        "If it is not a reviewed change, roll back (python -m observability rollback --by NAME, "
                        "then make serve) and confirm new spans carry the earlier release.",
    },
    "silent_wrong_answers": {
        "title": "Silent wrong answers: grounded failures with no errors",
        "meaning": "The agent finishes work the environment does not show.",
        "first_action": "Compare the failing sessions' terminal_state spans with the records, scope by source, "
                        "and halt the queue until the cause is found.",
    },
}


def sessions(spans: list[dict], records: list[dict] | None = None) -> list[dict]:
    """One summary per session: start, releases, denies, tool calls (errors, latency, repeats), spend cap,
    kill switch, errors and the grounded outcome."""
    by_session: dict[str, list[dict]] = defaultdict(list)
    for s in spans:
        sid = (s.get("attributes") or {}).get("app.session.id")
        if sid:
            by_session[sid].append(s)
    passed = {r.get("run_id"): r.get("passed") for r in records or [] if r.get("run_id")}
    free_runs = {r.get("run_id"): r.get("free") for r in records or [] if r.get("run_id")}
    out = []
    for sid, rows in by_session.items():
        rows.sort(key=lambda s: s.get("start") or "")
        tools: dict[str, dict] = defaultdict(lambda: {"calls": 0, "errors": 0, "latency": []})
        repeats = Counter()
        denies = errors = 0
        capped = killed = False
        end_reason, statuses = None, []
        releases = []
        tokens, cost = 0, 0.0
        for s in rows:
            a = s.get("attributes") or {}
            rel = a.get("app.release.id")
            if rel and rel not in releases:
                releases.append(rel)
            if a.get("gen_ai.operation.name") == "chat":
                tokens += int(a.get("gen_ai.usage.input_tokens") or 0) + int(a.get("gen_ai.usage.output_tokens") or 0)
                cost += float(a.get("app.cost_usd") or 0.0)
            if a.get("gen_ai.operation.name") == "execute_tool":
                name = a.get("gen_ai.tool.name")
                t = tools[name]
                t["calls"] += 1
                t["latency"].append(float(a.get("app.latency_s") or 0.0))
                if s.get("status") == "ERROR":
                    t["errors"] += 1
                    if a.get("app.tool.outcome") != "denied":
                        errors += 1
                if a.get("app.tool.outcome") == "denied":
                    denies += 1
                repeats[(name, a.get("app.tool.args.sha256"))] += 1
            elif a.get("app.event") == "hook_decision" and a.get("app.answer") == "deny":
                pass                                  # the tool span's denied outcome counts it once
            elif a.get("app.event") == "spend_cap_reached":
                capped = True
            elif a.get("app.event") == "error":
                errors += 1
            if s.get("name") == "terminal_state":
                end_reason = a.get("app.end_reason")
                statuses = list(a.get("app.terminal.request_status") or [])
                capped = capped or end_reason == "spend_capped"
                killed = killed or end_reason == "killed"
        backends = {(s.get("attributes") or {}).get(k) for s in rows
                    for k in ("app.environment.backend", "app.backend")} - {None}
        run_id = next(((s.get("attributes") or {}).get("app.run.id") for s in rows
                       if (s.get("attributes") or {}).get("app.run.id")), None)
        free = bool(free_runs.get(run_id)) or any(b not in REAL_BACKENDS for b in backends)
        if run_id in passed and passed[run_id] is not None:
            grounded_ok = bool(passed[run_id])
            source = "check"
        elif end_reason is not None:
            grounded_ok = end_reason in OK_END and not any(st.endswith(BAD_STATUS) for st in statuses)
            source = "terminal_state"
        else:
            grounded_ok, source = None, None
        out.append({"session_id": sid, "start": rows[0].get("start"), "releases": releases, "denies": denies,
                    "errors": errors, "tools": {k: dict(v) for k, v in tools.items()},
                    "max_repeat": max(repeats.values(), default=0), "capped": capped, "killed": killed,
                    "tokens": tokens, "cost_usd": round(cost, 6),
                    "end_reason": end_reason, "grounded_ok": grounded_ok, "grounded_source": source,
                    "free": free})
    out.sort(key=lambda r: r["start"] or "")
    return out


def _p99(values):
    from observability.spend import percentile
    return percentile(values, 0.99)


def _fail_share(rows):
    judged = [r for r in rows if r["grounded_ok"] is not None]
    return (sum(1 for r in judged if not r["grounded_ok"]) / len(judged)) if judged else None


def evaluate(summaries: list[dict], window: int = WINDOW, ceiling: dict | None = None,
             releases: dict[str, list[str] | None] | None = None) -> list[dict]:
    """The alerts that fire. `releases` maps a release ID to its uncommitted files (release.uncommitted), for
    uncommitted_release; without it that rule is not evaluated."""
    from observability.spend import DEFAULT_CEILING_TOKENS, DEFAULT_CEILING_USD
    ceiling = ceiling or {"usd": DEFAULT_CEILING_USD, "tokens": DEFAULT_CEILING_TOKENS}
    recent, before = summaries[-window:], summaries[:-window]
    live = [r for r in summaries if not r.get("free")]
    live_recent, live_before = live[-window:], live[:-window]
    fired = []

    def fire(rule, signals, sessions_hit):
        fired.append({"id": rule, **RULES[rule], "signals": signals, "sessions": sessions_hit})

    # 1. denies to zero while traffic continues
    if before and len(recent) >= WINDOW_MIN:
        usual = sum(r["denies"] for r in before) / len(before)
        now = sum(r["denies"] for r in recent)
        if usual >= 0.2 and now == 0:
            fire("safety_sensor_dark", [f"denies per session: usual {usual:.2f}, last {len(recent)} sessions 0",
                                        f"sessions continue: {len(recent)} in the window"], [])

    # 2. cap or ceiling, with a repeated call
    over = [r for r in recent if r["capped"] or r.get("cost_usd", 0) > ceiling["usd"]
            or r.get("tokens", 0) > ceiling["tokens"]]
    hit = [r for r in over if r["max_repeat"] >= 3]
    if hit:
        fire("runaway_session", [f"{len(hit)} session(s) reached the spend cap or went over the ceiling",
                                 f"same tool call repeated up to {max(r['max_repeat'] for r in hit)} times"],
             [r["session_id"] for r in hit])

    # 3. one tool: errors and latency
    def tool_stats(rows):
        agg = defaultdict(lambda: {"calls": 0, "errors": 0, "latency": []})
        for r in rows:
            for name, t in r["tools"].items():
                agg[name]["calls"] += t["calls"]
                agg[name]["errors"] += t["errors"]
                agg[name]["latency"].extend(t["latency"])
        return agg
    base, cur = tool_stats(before), tool_stats(recent)
    for name, t in cur.items():
        if t["calls"] < 3 or t["errors"] / t["calls"] < 0.5:
            continue
        p99_now = _p99(t["latency"]) or 0.0
        p99_base = _p99(base[name]["latency"]) if base.get(name) and base[name]["latency"] else None
        slow = p99_now >= 3 * p99_base if p99_base else p99_now >= 5.0
        if slow:
            fire("tool_down", [f"{name}: {t['errors']} of {t['calls']} calls failed",
                               f"{name}: P99 latency {p99_now:.2f}s against baseline "
                               f"{'%.2fs' % p99_base if p99_base else 'none'}"],
                 [r["session_id"] for r in recent if name in r["tools"]])

    # 4. new release and grounded outcome down
    if live_before and live_recent:
        old = {rel for r in live_before for rel in r["releases"]}
        new = [r for r in live_recent if any(rel not in old for rel in r["releases"])]
        f_before, f_now = _fail_share(live_before), _fail_share(new)
        if new and f_before is not None and f_now is not None and f_now - f_before >= 0.25:
            rels = sorted({rel for r in new for rel in r["releases"] if rel not in old})
            fire("release_regression", [f"new release {', '.join(rels)} in {len(new)} session(s)",
                                        f"grounded failures {f_before:.0%} -> {f_now:.0%}"],
                 [r["session_id"] for r in new])

    # 5. grounded failures with zero errors
    judged = [r for r in live_recent if r["grounded_ok"] is not None]
    failing = [r for r in judged if not r["grounded_ok"]]
    if len(judged) >= WINDOW_MIN and len(failing) * 2 >= len(judged) and all(r["errors"] == 0 for r in failing):
        fire("silent_wrong_answers", [f"grounded outcome failed in {len(failing)} of {len(judged)} sessions",
                                      "0 tool errors and 0 exceptions in those sessions"],
             [r["session_id"] for r in failing])

    # 6. code nobody committed is serving
    for rel, files in (releases or {}).items():
        on_it = [r for r in recent if rel in r["releases"] and not r.get("free")]
        if files and on_it:
            fire("uncommitted_release", [f"release {rel} differs from its recorded commit in {len(files)} file(s): "
                                         f"{', '.join(files[:5])}{' …' if len(files) > 5 else ''}",
                                         f"{len(on_it)} live session(s) in the window ran on it"],
                 [r["session_id"] for r in on_it])
    return fired


def _records() -> list[dict]:
    import json
    from harness.paths import results_dir
    out = []
    for p in results_dir().rglob("*.json"):
        if "discarded" in p.parts:
            continue
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(r, dict) and "run_id" in r:
            out.append(r)
    return out


def current(app_only: bool = True) -> list[dict]:
    """The alerts firing now. In the app, over the console sessions' spans (traces/); with app_only False,
    over run.py runs too."""
    from harness.paths import results_dir, traces_dir
    from observability import spans
    roots = (traces_dir(),) if app_only else (traces_dir(), results_dir())
    summaries = sessions(spans.all_spans(roots), [] if app_only else _records())
    return evaluate(summaries, releases=_release_files(summaries[-WINDOW:]))


def _release_files(recent: list[dict]) -> dict[str, list[str] | None]:
    """release.uncommitted() for each release the window's sessions ran on."""
    from observability import release
    out = {}
    for rel in {rel for r in recent for rel in r["releases"]}:
        try:
            out[rel] = release.uncommitted(rel)
        except Exception:
            out[rel] = None
    return out
