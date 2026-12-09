# The rollback and kill-switch drill (Part 3, task 4)

*Owner: claudea (C4). The procedure and a rehearsal, 2026-12-09. **The drill itself has not been run yet.** It
needs a named operator and a confirmer from outside the team, recorded below.*

## Procedure

`ops/drill.sh <scratch copy of the repo>` runs the steps below. It runs on a scratch copy because step 2 edits a
prompt on disk. On the real system, the operator runs the same commands against the app as served.

1. Serve release A (`make serve`; the app records the release at start-up). Run one console turn.
2. Change a prompt on disk: the covering-email instruction in `agent/workflows.py`. Restart; this is release B.
   Run a turn; its spans carry B.
3. **Rollback, timed** from the command to the first span on the earlier release:
   `python -m observability rollback --by NAME`, then `make serve`, then run a turn.
4. **Query** that new spans carry A: `python -m observability spans query --release <A> --since <time of step 3>`.
5. **Kill switch, timed** from the pull to the run's end: `python -m observability kill on --by NAME` (or `/ops`).
   Run a turn. Its first tool call is refused with error type `killed`, the run ends `killed`, and the banner
   shows on every page. Then `kill off`.
6. The outside confirmer reads steps 3–5 from the traces page and the spans, not from the operator's account,
   and signs below.

## Rehearsal (not the drill)

Run 2026-12-09, 13:57 UTC, by claudea's Claude Code session. It used a scratch copy of `claudea-final` at
`62acc04` plus the uncommitted kill-switch workflow fix, on the scripted model `tests.test_approval:SendsAfterApproval`
(no key, no tokens), with the turn "Handle REQ-SYN-thread-2001: prepare its quarterly report and draft the email."

| Step | Result |
|---|---|
| 1 | Release A `rel-0ff69f486a8a`; session `s-20261209-075727-6e0b`, 4 tool spans, all on A |
| 2 | Release B `rel-2de5149bfa07` (one changed file, `agent/workflows.py`); session `s-20261209-075729-85a2`, spans all on B |
| 3 | `rolled back rel-2de5149bfa07 -> rel-0ff69f486a8a changed ['agent/workflows.py']`; **1.4 s** from the command to the next turn's spans (including the restart) |
| 4 | `spans query --session s-20261209-075730-c8a8` → `rel-0ff69f486a8a … invoke_agent console`: the new spans carry A |
| 5 | **0.11 s** from the pull to the turn's end. Its one tool span is `parse_file` with `error.type=killed`; no other tool ran; the page showed "Kill switch engaged by drill-rehearsal" |

The rehearsal found one fault, fixed before this file was written: the plain-code workflow ended a killed run as
`tool_error`. It now ends `killed` (`agent/workflows.py`;
test `KillSwitchTest.test_a_plain_code_workflow_ends_killed_and_writes_nothing`).

## The drill (to fill in when it runs)

| Field | Value |
|---|---|
| Date and time | [claudea: when it runs] |
| Build | [commit and release ID] |
| Operator who ran it | [name] |
| Time taken, rollback (command → first span on the earlier release) | [s] |
| Time taken, kill switch (pull → run ended `killed`) | [s] |
| Confirmed by (outside the team), from the traces | [name and role; booked at gate 0, `PLAN_FINAL.md` §7] |
| What they checked | [the spans query output and the `killed` tool span] |
