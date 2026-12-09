# Myron's check of Claudea's operational evidence (review rotation)

*PLAN_FINAL.md section 8: "Myron checks Claudea's operational evidence." Checked 2026-12-09 at `cd15ffa`
(origin/main), offline, on Windows with `PYTHONUTF8=1`. One run of each command. `ops/readiness.md` is Claudea's
file: this note gives her what to record there; it does not edit it.*

## What was run

```sh
PYTHONUTF8=1 .venv/Scripts/python.exe -m unittest tests.test_observability -v
```

Result: `Ran 27 tests in 54.165s` / `OK` (SpansTest 6, SpendCapTest 4, KillSwitchTest 5, ReleaseTest 3,
AlertsTest 8, AppTracesTest 1). One `ResourceWarning` (an unclosed trace file at `app/main.py:263`): not a
failure, worth a `with` block.

Beyond the tests, I read the code for each row's central claim:

| Row | Claim checked | How | Finding |
|---|---|---|---|
| 1 Grounded success signal | the check reads the sandbox; `terminal_state` reads the environment | `harness/runner.run_check` docstring and body; `ops/telemetry.md` row 6; `SpansTest` | holds: a check that raises fails the run; `terminal_state` reads request status, reports, drafts and sends from the sandbox |
| 2 Session-scoped traces, capture set | six things captured; content off by default | `ops/telemetry.md` rows 1–6; `SpansTest` (content off by default, whole-session sampling, a deny keeps its session, untrusted outside turn marked) | holds |
| 3 Spend cap covers sub-agents | every model call passes `agent/context.create` | searched `agent/`, `app/`, `observability/` for any model call outside `agent/context.py` (`client.create(`, `.messages.create(`, `chat.completions`): **none found**; `context.create` checks the kill switch and `spend.before_call` before, and `spend.record` after, each call; `SpendCapTest` (durable count, survives restart, counts resumed approvals) | holds on `main`; the split roles on `m2-split` remain untested against the cap, as the row already says |
| 4 Composite alerts with a first action | five alerts, two signals each, a first action each | `ops/signals.md`; `AlertsTest` (each alert fires on its two signals, either alone does not, quiet traffic fires nothing, the banner shows on the app's pages) | holds; `safety_sensor_dark` is the required "denies fall to zero while traffic continues" alert |
| 5 Release artifact, one identifier | the ID covers prompts, tool definitions, switches and settings only | `ReleaseTest` (identifier coverage, rollback writes the previous release and new spans carry it, rollback refuses without a kept copy) | holds |
| 6 Rollback exercised | needs the outside-team drill | not mine to confirm | stays failing until the drill runs |
| 7 Kill switch outside the agent | hook first; refused calls not retried | `KillSwitchTest` (hook refuses first, registry does not retry, workflows and run.py runs end `killed` with nothing written, the /ops page pulls and releases it) | the code evidence holds; the row still needs the outside-team drill |
| 8 Runbook with purge, on-call owner | owner agreed | not a code check | stays failing until an owner agrees |

## For Claudea to record

Rows 1, 2, 4 and 5: confirmed by myron, 2026-12-09, `cd15ffa`, by the tests and reads above. Row 3: confirmed by
myron for `main`, with the existing note that `m2-split` is untested. Rows 6–8 are not confirmed by this check.

Not checked: live-model sessions (none were run), the app in a browser, and anything on branches other than
`origin/main`.
