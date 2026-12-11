# The rollback and kill-switch drill (Part 3, task 4)

*Owner: claudea (C4). The procedure and a rehearsal, 2026-12-09. **The drill ran on 2026-12-10, witnessed by
Ellie Chen (claudea's roommate, not on the team)**; see the table at the end.*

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

## Rehearsal 2 (not the drill): the current build on Windows

Run 2026-12-10, 12:07 local (UTC−6), by myron's Claude Code session, with `ops/drill.sh` on a scratch `git archive` of
`myron-m3` at `91de1d5` (main at `959e812` merged), same scripted milestone model, no key. On Windows the script needs
`PY` to be a path without spaces (it is unquoted), so a one-line wrapper around `.venv\Scripts\python.exe` was used.

| Step | Result |
|---|---|
| 1 | release A `rel-ee5164c62de5`; session `s-20261210-120728-cb45` |
| 2 | release B `rel-a3031470ecac` (`agent/workflows.py` changed); session `s-20261210-120732-0c06` |
| 3 | `rolled back rel-a3031470ecac -> rel-ee5164c62de5 changed ['agent/workflows.py']`; **6.8 s** from the command to the next turn's spans, including the restart (Windows; 1.34 s on 2026-12-09) |
| 4 | `spans query --session s-20261210-120739-0f22` → `rel-ee5164c62de5 … invoke_agent console`: the new spans carry A |
| 5 | **1.19 s** from the pull to the run's end; session `s-20261210-120744-7a9a`: tool spans `[('parse_file', 'killed')]`, end `['killed']`; the page showed "Kill switch engaged by drill-rehearsal" |

## Rehearsal 3 (not the drill): no outside witness

Run 2026-12-10, 19:29–19:35 local (UTC−6). Operator: myron, with his Claude Code session running `ops/drill.sh` on a scratch
`git archive` of `myron-m3` at `e05ac64e`. Same scripted milestone model, no key, same `PY` wrapper as rehearsal 2. The
outside witness was not there, so **this run does not fill the drill table below.** Afterwards the app was served
from the scratch copy, and both sessions' `/traces/session/<id>` pages were read: the step-3 page shows only
`rel-9905092f906f`, and the step-5 page shows the `killed` tool span on the same release.

| Step | Result |
|---|---|
| 1 | release A `rel-9905092f906f`; session `s-20261210-193409-d8dd` |
| 2 | release B `rel-8de54e51bb2b` (`agent/workflows.py` changed); session `s-20261210-193433-6d47` |
| 3 | `rolled back rel-8de54e51bb2b -> rel-9905092f906f changed ['agent/workflows.py']`; **19.34 s** from the command to the next turn's spans, including the restart (6.8 s in rehearsal 2 on the same machine); session `s-20261210-193452-0487` |
| 4 | `spans query --session s-20261210-193452-0487` → `rel-9905092f906f … invoke_agent console`: the new spans carry A |
| 5 | **0.84 s** from the pull to the run's end; session `s-20261210-193459-b51e`: tool spans `[('parse_file', 'killed')]`, end `['killed']`, release `{'rel-9905092f906f'}`; the page showed "Kill switch engaged by drill-rehearsal" |

**What it found.** The rollback took about three times as long as in rehearsal 2, and step 1 took about 5 minutes
from the script's start to the first turn (19:29:15 to 19:34:09). The cause was not checked. The step-3 time covers
stopping the app, the rollback command, the restart and one turn, and these were not timed separately. When the
witnessed drill runs, allow for a slow first start.

## How the witnessed drill is run (written for myron; claudea ran it on 2026-12-10)

1. Book the witness (someone outside the three of us) for 15 minutes; share the screen or sit together.
2. On a scratch copy of the recording commit (`git archive <commit> | tar -x -C <dir>`), run
   `bash ops/drill.sh <dir>` (on Windows with `PY` pointing at a Python path without spaces).
3. Read out each step's line as it prints. Then open the app's `/traces` page for the step-3 and step-5 sessions and
   let the witness read the release ID on the new spans and the `killed` tool span themselves.
4. Fill in the table below with the printed times and IDs; the witness writes their name and role.

## The drill (run 2026-12-10)

| Field | Value |
|---|---|
| Date and time | 2026-12-10, 19:11:49–19:13:50 CST (01:11–01:13 UTC, 12-11) |
| Build | `10947c34` (a `git archive` scratch copy), on macOS; release A `rel-9905092f906f`, release B `rel-f8f056b4ca31` (`agent/workflows.py` changed); scripted milestone model, no key |
| Operator who ran it | claudea (with her Claude Code session: `bash ops/drill.sh <copy>`, operator name `claudea`) |
| Time taken, rollback (command → first span on the earlier release) | **31.94 s**, including the restart (`rolled back rel-f8f056b4ca31 -> rel-9905092f906f changed ['agent/workflows.py']`; session `s-20261210-191327-aa13`). Slower than the rehearsals (1.34 s, 6.8 s) on a heavily loaded machine |
| Time taken, kill switch (pull → run ended `killed`) | **0.12 s** (session `s-20261210-191333-deb1`: tool spans `[('parse_file', 'killed')]`, end `['killed']`; the page showed "Kill switch engaged by claudea") |
| Confirmed by (outside the team), from the traces | Ellie Chen (claudea's roommate, not on the team), 2026-12-10, on claudea's laptop |
| What they checked | On `/traces/session/s-20261210-191327-aa13`: every span carries `rel-9905092f906f`, the earlier release. On `/traces/session/s-20261210-191333-deb1`: the tool call `parse_file · denied` (01:13:33.136 UTC) and the end "killed: the kill switch is engaged; no tool call runs and nothing more was written" (01:13:33.139). Read from the pages, not from the operator's account |
| Note | A first attempt at 19:06 was discarded: two runs of the script shared one folder and port, so its restarts failed ("address already in use"). The run above was on a fresh copy, alone, with no bind errors in its `serve.log` |
