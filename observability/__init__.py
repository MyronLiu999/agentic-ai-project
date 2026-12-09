"""Operations (final project, Part 3; owner: claudea, C1-C5): what someone else needs to run the system.

    observability/store.py      the durable operations file, state/ops.sqlite3 (never reset by a seed)
    observability/release.py    the release identifier over every release-affecting file; snapshots; rollback
    observability/killswitch.py the kill switch, engaged outside the agent (CLI or the app's /ops page)
    observability/spend.py      one spend cap per session, durable across restarts, every model call counted
    observability/spans.py      session-scoped OpenTelemetry spans, traces/<session>.spans.jsonl
    observability/alerts.py     composite alerts, each two signals and a first action, shown in the app
    observability/__main__.py   the operator's commands: python -m observability --help

The agent never imports this package to decide anything: the hook asks killswitch.engaged(), the model-call
path asks spend.before_call(), and the service flushes spans after each entry point returns. The app reads it
directly (it is not part of agent/), so the operations views live where the operator works.
"""
