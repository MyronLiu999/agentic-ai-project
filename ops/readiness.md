# The eight readiness rows (Part 3, task 8; slide 57)

*Owner: claudea (C5). Written 2026-12-09. The standard for evidence is "someone other than its owner confirmed
it". **No row is confirmed yet**, so every row reads failing until a teammate (or, for 6 and 7, the outside drill
verifier) checks it and signs.*

| # | Row | Evidence | Owner | Confirmed by | Status |
|---|---|---|---|---|---|
| 1 | A grounded success signal, not from the agent | Every task's check reads the sandbox (`checks/`, `harness/runner.run_check`); in the app, the `terminal_state` span reads request status, reports and sends from the sandbox | abraham (eval), claudea (spans) | [teammate] | failing: not confirmed |
| 2 | Session-scoped traces with the capture set | `observability/spans.py`; [telemetry.md](telemetry.md) maps the six things; `tests/test_observability.py` `SpansTest` | claudea | [abraham or myron] | failing: not confirmed |
| 3 | A spend cap that covers sub-agents | `observability/spend.py` at `agent/context.create`, the one path for every model call; `SpendCapTest`. On `main` the "second agent" is the critique's revision call and the plan's calls, both counted; the split roles on `m2-split` are not merged and **untested** against the cap | claudea | [teammate] | failing: not confirmed; split topology untested |
| 4 | Composite alerts that each name a first action | `observability/alerts.py`, five alerts; [signals.md](signals.md); `AlertsTest` | claudea | [teammate] | failing: not confirmed |
| 5 | A release artifact with one identifier | `observability/release.py`; [release.md](release.md); `ReleaseTest` | claudea | [teammate] | failing: not confirmed |
| 6 | A rollback path that has been exercised | Rehearsed 2026-12-09 ([drill.md](drill.md)); the drill itself has not run | claudea | [outside the team] | failing: drill not run |
| 7 | A kill switch outside the agent | `observability/killswitch.py`, hook first; rehearsed ([drill.md](drill.md)) | claudea | [outside the team] | failing: drill not run |
| 8 | An incident runbook with the purge step, and an on-call owner | [runbook.md](runbook.md), with the memory purge; **no on-call owner has agreed** | claudea, myron | [teammate] | failing: no owner |
