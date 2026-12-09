"""The operator's commands (claudea, final C1-C4). Run from the repository root:

    python -m observability release                  the release on disk now, and whether the app has seen it
    python -m observability release snapshot         record it and keep a copy of its files (the app does this at start)
    python -m observability release list             every release seen, oldest first, and every rollback
    python -m observability release diff A B         the files two releases differ in
    python -m observability rollback --by NAME [--to REL]   write the previous (or named) release back; then make serve
    python -m observability kill on|off --by NAME [--reason TEXT]   the kill switch
    python -m observability kill status
    python -m observability spend [--results ARM ...]  cost per session P50/P99, the count above the ceiling, capped
    python -m observability spans query [--release REL] [--session S] [--name N] [--since ISO]
    python -m observability spans export TRACE.jsonl [--release REL]   backfill spans from a finished dev trace
    python -m observability spans scope SOURCE       sessions that read SOURCE (outside:<thread>, request:<id>, ...),
                                                     and every write and denial after it, from the spans
    python -m observability alerts                   the composite alerts firing now
    python -m observability prune --days 30          delete span files older than the retention period

Nothing here is a tool: the agent cannot call any of it.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from harness import ROOT


def _print(value) -> None:
    print(json.dumps(value, indent=2, default=str))


def cmd_release(args) -> int:
    from observability import release
    if args.action == "snapshot":
        rid = release.register(ROOT, keep_files=True)
        print(rid)
    elif args.action == "list":
        _print({"releases": release.history(), "events": release.events()})
    elif args.action == "diff":
        _print(release.diff(args.a, args.b))
    else:
        rid = release.current(ROOT)
        seen = any(r["id"] == rid for r in release.history())
        _print({"release": rid, "files": len(release.files(ROOT)), "recorded": seen})
    return 0


def cmd_rollback(args) -> int:
    from observability import release
    started = time.monotonic()
    done = release.rollback(ROOT, to=args.to, who=args.by)
    done["seconds"] = round(time.monotonic() - started, 3)
    _print(done)
    print("Restart the app now (make serve): switches and settings are read at start-up.", file=sys.stderr)
    return 0


def cmd_kill(args) -> int:
    from observability import killswitch
    if args.state == "on":
        _print(killswitch.engage(args.by, args.reason))
    elif args.state == "off":
        _print(killswitch.release(args.by, args.reason))
    else:
        _print({"engaged": killswitch.engaged(), "log": killswitch.log()[-10:]})
    return 0


def cmd_spend(args) -> int:
    from observability import spend
    if args.results:
        from harness import records
        from harness.paths import results_dir
        rows = []
        for arm in args.results:
            for r in records.read(results_dir() / arm):
                rows.append({"session_id": r["run_id"], "cost_usd": float(r.get("cost_usd") or 0.0),
                             "tokens": int((r.get("tokens") or {}).get("total") or 0),
                             "capped_at": r.get("end_reason") == spend.END_REASON or None,
                             "latency_s": r.get("latency_s")})
        out = spend.summary(rows, spend.caps())
        out["latency_p99_s"] = spend.percentile([r["latency_s"] or 0.0 for r in rows], 0.99)
    else:
        out = spend.summary(None, spend.caps())
        from observability import spans
        turns = [s["duration_ms"] / 1000 for s in spans.all_spans() if s["name"].startswith("invoke_agent")]
        out["turn_latency_p99_s"] = spend.percentile(turns, 0.99)
    _print(out)
    return 0


def cmd_spans(args) -> int:
    from observability import spans
    if args.action == "export":
        print(spans.export(args.trace, release_id=args.release))
        return 0
    if args.action == "scope":
        _print(spans.scope(spans.all_spans(), args.trace))
        return 0
    rows = spans.all_spans()
    where = {}
    if args.release:
        where["app.release.id"] = args.release
    if args.session:
        where["app.session.id"] = args.session
    rows = spans.query(rows, **where)
    if args.name:
        rows = [s for s in rows if s["name"].startswith(args.name)]
    if args.since:
        rows = [s for s in rows if (s.get("start") or "") >= args.since]
    rows.sort(key=lambda s: s.get("start") or "")
    for s in rows[-args.limit:]:
        a = s["attributes"]
        print(f"{s['start']}  {a.get('app.release.id')}  {a.get('app.session.id')}  {s['name']}  {s['status']}")
    print(f"{len(rows)} spans", file=sys.stderr)
    return 0


def cmd_alerts(_args) -> int:
    from observability import alerts
    _print(alerts.current(app_only=False))
    return 0


def cmd_prune(args) -> int:
    from harness.paths import results_dir, traces_dir
    cutoff = time.time() - args.days * 86400
    removed = []
    for base in (traces_dir(), results_dir()):
        for p in Path(base).rglob("*.spans.jsonl"):
            if p.stat().st_mtime < cutoff:
                p.unlink()
                removed.append(str(p))
    _print({"removed": removed})
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m observability", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("release")
    r.add_argument("action", nargs="?", default="show", choices=["show", "snapshot", "list", "diff"])
    r.add_argument("a", nargs="?")
    r.add_argument("b", nargs="?")
    r.set_defaults(fn=cmd_release)
    rb = sub.add_parser("rollback")
    rb.add_argument("--by", required=True)
    rb.add_argument("--to")
    rb.set_defaults(fn=cmd_rollback)
    k = sub.add_parser("kill")
    k.add_argument("state", choices=["on", "off", "status"])
    k.add_argument("--by", default="")
    k.add_argument("--reason", default="")
    k.set_defaults(fn=cmd_kill)
    s = sub.add_parser("spend")
    s.add_argument("--results", nargs="*")
    s.set_defaults(fn=cmd_spend)
    sp = sub.add_parser("spans")
    sp.add_argument("action", choices=["query", "export", "scope"])
    sp.add_argument("trace", nargs="?")
    sp.add_argument("--release")
    sp.add_argument("--session")
    sp.add_argument("--name")
    sp.add_argument("--since")
    sp.add_argument("--limit", type=int, default=40)
    sp.set_defaults(fn=cmd_spans)
    a = sub.add_parser("alerts")
    a.set_defaults(fn=cmd_alerts)
    p = sub.add_parser("prune")
    p.add_argument("--days", type=int, default=30)
    p.set_defaults(fn=cmd_prune)
    args = ap.parse_args(argv)
    if args.cmd == "kill" and args.state != "status" and not args.by.strip():
        ap.error("kill on/off needs --by NAME")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
