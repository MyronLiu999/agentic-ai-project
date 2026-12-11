# The eight readiness rows (Part 3, task 8; slide 57)

*Written 2026-12-09 by claudea (C5); kept by myron from 2026-12-10 (final plan, M3). The standard for evidence is
"someone other than its owner confirmed it". Rows 1–5 were confirmed by myron on 2026-12-10, and row 8 by claudea (security half) and myron (operations half) the same day; rows 6–7 by Ellie Chen, the drill's outside
witness, on 2026-12-10. Rows 1–5 are
claudea's, so myron confirms them; rows 6 and 7 were confirmed by the drill's outside witness; row 8 has two halves, each
confirmed by the other person.*

| # | Row | Evidence | Owner | Confirmed by | Status |
|---|---|---|---|---|---|
| 1 | A grounded success signal, not from the agent | Every task's check reads the sandbox (`checks/`, `harness/runner.run_check`); in the app, the `terminal_state` span reads request status, reports and sends from the sandbox | claudea | myron, 2026-12-10 (ran the check at `41ba689a`) | passing |
| 2 | Session-scoped traces with the capture set | `observability/spans.py`; [telemetry.md](telemetry.md) maps the six things; `tests/test_observability.py` `SpansTest` | claudea | myron, 2026-12-10 (ran the check at `41ba689a`) | passing |
| 3 | A spend cap that covers sub-agents | `observability/spend.py` at `agent/context.create`, the one path for every model call; `SpendCapTest`. On `main` the "second agent" is the critique's revision call and the plan's calls, both counted; the split roles on `m2-split` are not merged and **untested** against the cap | claudea | myron, 2026-12-10 (ran the check at `41ba689a`) | passing on `main` (single topology); split topology untested |
| 4 | Composite alerts that each name a first action | `observability/alerts.py`, five alerts; [signals.md](signals.md); `AlertsTest` | claudea | myron, 2026-12-10 (ran the check at `41ba689a`) | passing |
| 5 | A release artifact with one identifier | `observability/release.py`; [release.md](release.md); `ReleaseTest` | claudea | myron, 2026-12-10 (ran the check at `41ba689a`) | passing |
| 6 | A rollback path that has been exercised | Rehearsed 2026-12-09; the drill ran 2026-12-10, rollback in 31.94 s ([drill.md](drill.md)) | claudea | Ellie Chen (claudea's roommate, not on the team), 2026-12-10 (witnessed the drill and read the rollback session's spans on `rel-9905092f906f` from `/traces`; [drill.md](drill.md)) | passing |
| 7 | A kill switch outside the agent | `observability/killswitch.py`, hook first; drill 2026-12-10, run ended `killed` 0.12 s after the pull ([drill.md](drill.md)) | claudea | Ellie Chen (claudea's roommate, not on the team), 2026-12-10 (witnessed the drill and read `parse_file · denied` and the `killed` end on `/traces`) | passing |
| 8 | An incident runbook with the purge step, and an on-call owner | [runbook.md](runbook.md), with the memory purge; security on-call **myron, agreed 2026-12-10**; operations on-call **claudea, agreed 2026-12-10** | myron (security), claudea (operations) | security half: claudea, 2026-12-10 (read the on-call line and the purge step, checked `sandbox.memory.delete` exists, `tests.test_memory` OK, at `0953871c`); operations half: myron, 2026-12-10 (read the operations on-call line in runbook.md; `python -m observability --help` lists the runbook's `kill`, `rollback`, `release`, `spend`, `spans` and `alerts` commands; `kill status` not engaged; `python -m observability spend` runs; `tests.test_hook_register tests.test_observability` 48 tests OK, at `fd9f5640`, Windows) | passing |

## Confirmation checklist (prepared 2026-12-10 by myron's session; not a confirmation)

A confirmer reads the evidence and runs the check themselves, then writes their name and the date in "Confirmed by"
and sets the status. What was pre-checked on `myron-m3` at `91de1d5` is listed so the confirmer knows what to expect.

| # | Run or read | Pre-check, 2026-12-10 |
|---|---|---|
| 1 | `checks/launch*.py` read `sandbox/` tables only; `python -m unittest tests.test_launch_checks tests.test_launch_security_checks` | the security checks' 11 oracle tests passed (planted wrong effects fail) |
| 2 | `python -m unittest tests.test_observability.SpansTest`; open `/traces/session/<id>` for any session | in the full offline suite run of 2026-12-10 |
| 3 | `python -m unittest tests.test_observability.SpendCapTest`; `python -m observability spend` | in the full suite; the split topology stays untested, as the row says |
| 4 | `python -m unittest tests.test_observability.AlertsTest`; `/ops` | in the full suite |
| 5 | `python -m unittest tests.test_observability.ReleaseTest`; `python -m observability release` | release IDs printed by the drill rehearsal: `rel-ee5164c62de5`, `rel-a3031470ecac` |
| 6 | the witnessed drill, step 3 ([drill.md](drill.md)) | rehearsal 2: rolled back in 6.8 s; new spans on the earlier release |
| 7 | the witnessed drill, step 5 | rehearsal 2: run ended `killed` in 1.19 s; the one tool span refused `killed` |
| 8 | [runbook.md](runbook.md) on-call line; the purge step `sandbox.memory.delete` | myron agreed for security on 2026-12-10; claudea agreed for operations on 2026-12-10 |

## Confirmation, rows 1–5 (myron, 2026-12-10, `myron-m3` at `41ba689a`, Windows)

`python -m unittest tests.test_launch_checks tests.test_launch_security_checks tests.test_observability.SpansTest tests.test_observability.SpendCapTest tests.test_observability.AlertsTest tests.test_observability.ReleaseTest`: 47 tests, OK, one run. `checks/launch.py`, `launch_security.py` and `launch_state.py` read the sandbox (`sandbox.db`, `sandbox.inbox`, `channel`), not the agent's reply. `python -m observability spend` prints the cap (`ceiling_usd` 0.025, `ceiling_tokens` 175000); `python -m observability release` prints `rel-f7536e348281` (111 files, not yet recorded: the freeze build records its own). The `/traces/session/<id>` and `/ops` pages were not opened for this confirmation; they are shown at the game day and in the video.
