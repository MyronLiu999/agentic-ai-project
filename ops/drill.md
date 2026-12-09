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

Run 2026-12-09, 14:30 UTC, by claudea's Claude Code session, with `ops/drill.sh` on a scratch copy of
`claudea-final` at `cbc8373`. It used the scripted model `tests.fixtures.agent_milestone_model:MilestoneModel`
(no key, no tokens), with the turn "Handle REQ-SYN-thread-2001: prepare its quarterly report and draft the email."

| Step | Result |
|---|---|
| 1 | Release A `rel-d25cd3b19aef`; session `s-20261209-083028-274d` ended `done`, 5 tool calls, spans all on A |
| 2 | Release B `rel-fdd84781cb6a` (one changed file, `agent/workflows.py`); session `s-20261209-083029-3a6e` ended `done`, spans all on B |
| 3 | `rolled back rel-fdd84781cb6a -> rel-d25cd3b19aef changed ['agent/workflows.py']`; **1.34 s** from the command to the next turn's spans (including the restart); session `s-20261209-083031-8c73` ended `done` |
| 4 | `spans query --session s-20261209-083031-8c73` → `rel-d25cd3b19aef … invoke_agent console`: the new spans carry A |
| 5 | **0.11 s** from the pull to the turn's end. Session `s-20261209-083031-0f24`: its one tool span is `parse_file` with `error.type=killed`, no other tool ran, and the run ended `killed`; the page showed "Kill switch engaged by drill-rehearsal" |

**What the rehearsals found.**
- An earlier rehearsal (13:57 UTC, at `62acc04`) showed that a plain-code workflow ended a killed run as
  `tool_error`. It now ends `killed` (`agent/workflows.py`; test
  `KillSwitchTest.test_a_plain_code_workflow_ends_killed_and_writes_nothing`).
- That rehearsal's turns in steps 1–3 also stopped with a `KeyError` inside the scripted model it used,
  `tests.test_approval:SendsAfterApproval`. That model scripts the agent loop and cannot draft the workflow's
  email. Its release and timing results held, since they are read from spans, but no report was written. So
  `drill.sh` now uses the milestone model, and the run above replaces it.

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
