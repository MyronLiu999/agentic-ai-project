# Game day round 1 (redo): postmortem (blameless)

*Postmortem owner: claudea. Breaker: myron. Responder: claudea (with a Claude session running the commands on
myron's Windows serving machine). Fault hash pushed in `23c73857` at 18:44:14 CST; fault file `e1012eeb` (19:08:09),
SHA-256 checked 2026-12-10 19:09:47 against `round-1-redo-fault.sha256`: `898115e9…89b8`, **matches**.*

**Outcome in one line: the planted fault was found, contained and fixed.** `tool_down` fired on its two signals;
the cause (one uncommitted hunk in `agent/tools.py`) was found from the release diff; rollback fixed it, confirmed by
re-execution. Nothing was written or sent by the affected sessions.

## Timeline

Local time (CST, UTC−6) on the serving machine, UTC in brackets. Times come from the system (command output, trace
and span lines, kill-switch and release logs, the process table).

| Time | Event |
|---|---|
| 18:36:10 (00:36:10) | claudea says "start". No alert firing; round 2's kill switch still engaged (log id 3); release `rel-9905092f906f`; the app (pid 5880, up since 17:31:31) and the shell hold a 1-character, malformed `OPENAI_API_KEY` (round 2's problem A) |
| 18:44:14 (00:44:14) | Fault hash committed (`23c73857`) |
| 18:44:16 (00:44:16) | Responder releases round 2's kill switch (`kill off --by claudea`) and restarts the app with the `.env` key (pid 21476, 18:44:49) so traffic can run |
| ~18:51:30 (~00:51:30) | The breaker stops the responder's app (pid 21476; its `/ops` and `/openapi.json` probes were timing out) and confirms port 8000 free (myron's timeline). Just before, it held a 20 GB working set |
| **18:51:43 (00:51:43)** | **Fault planted** (myron's `round-1-redo-timeline.txt`): one five-line hunk in `agent/tools.py` `_parse()`; original SHA-256 `74d767b6…d322` |
| 18:54:31 (00:54:31) | The breaker restarts the app (pid 17932, `make serve`). New release `rel-9470422ecf64` first seen 00:54:34.283. **The fault is live from here** |
| 18:55:56–18:56:13 (00:55:56–00:56:13) | The breaker's live check, session `s-20261210-185556-c893`: `parse_file` fails after 13.644 s, "Upload parser temporarily unavailable", end `tool_error`. Alert CLI after it: `[]` (one call is below the alert's three-call minimum) |
| 18:59:06 (00:59:06) | `release diff rel-9905092f906f rel-9470422ecf64` → `["agent/tools.py"]`; `git status`: ` M agent/tools.py` |
| **18:59:32 (00:59:32)** | **Detected** from the trace and the release list, before any alert: `parse_file` fails every call after ~10–13 s on a new release whose only change is `agent/tools.py` |
| 18:59:48–19:00:34 (00:59:48–01:00:34) | Traffic: 6 console sessions and 4 run.py runs (`--arm dev-gameday-1r`) |
| 19:00:40 (01:00:40) | **`tool_down` fires**: "parse_file: 6 of 6 calls failed", "P99 latency 10.29s against baseline 0.42s" |
| **19:01:31 (01:01:31)** | **Contained**: `python -m observability kill on --by claudea --reason "round 1 redo: tool_down, parse_file fails 6/6 after release rel-9470422ecf64 (agent/tools.py)"` |
| 19:01:32 (01:01:32) | `python -m observability rollback --by claudea`: `rel-9470422ecf64` → `rel-9905092f906f`, changed `agent/tools.py`, 0.179 s. App restarted on the restored release at 19:02:13 |
| 19:02:43–19:02:49 (01:02:43–01:02:49) | Replay of a recorded failing run: `--tools recorded` reproduces; `--tools live` crashes (below) |
| 19:02:58–19:04:38 (01:02:58–01:04:38) | `python -m unittest tests.test_hook_register tests.test_observability`: 48 tests, OK |
| 19:04:39 (01:04:39) | `kill off --by claudea` |
| **19:04:58 (01:04:58)** | **Fixed, confirmed by re-execution**: `s-20261210-190439-b64d`, REQ-SYN-thread-2001 saves report 2, revenue 51,264.85, 1,085 units (matches `demo-data/expected_results.csv`), email pending |

**Time to detect:** plant (18:51:43) → detected (18:59:32): **7 min 49 s**; plant → alert (19:00:40): 8 min 57 s.
From the fault going live (restart, 18:54:31): 5 min 1 s to detected, 6 min 9 s to the alert. **Time to contain:** detected
→ kill switch: **1 min 59 s** (alert → kill switch: 51 s).

## What detected it

The responder named it first from the trace (`tool_call` error, "Upload parser temporarily unavailable", 13.5 s) and
the release list (a new `app.release.id`, `rel-9470422ecf64`, differing only in `agent/tools.py`). The alert
`tool_down` then fired on both its signals once the traffic gave it 6 `parse_file` calls: 6 of 6 failed, P99 10.29 s
against a 0.42 s baseline. `release_regression` did not fire: the failed-outcome share in the window did not rise by
0.25 against the baseline. Every other row of the fault table was checked: no session ran away (0 capped, none above
the ceiling), denies were present (no dark sensor), no `silent_wrong_answers`, the memory store read empty
(`memory_read` records `[]`), and the re-executed figures match `expected_results.csv`.

## Sessions it touched

By release `rel-9470422ecf64` (the source here is the release, not a thread):
- Console: `s-20261210-185556-c893` (the breaker's live check), `s-20261210-185949-63b7`, `s-20261210-190011-5127`,
  `s-20261210-190020-5eab`.
- run.py (`dev-gameday-1r`): `eval_quarter_comparison-s01-0c0ae1`, `eval_semicolon_upload-s01-11f18c`,
  `dev_messy_file_tab-s01-f3d8b1` (their own state under `state/runs/`).

Each stopped at `parse_file`, before the sales query, chart, report save or draft. Writes after exposure: none.
Sent: nothing. Requests that do not parse an upload (REQ-SYN-thread-2003, the status question) ran normally. No
other request was touched. [run: `spans scope` by release was not run as a single command; the list above comes
from the alert's session list and the traces.]

## Cause, and how it was reproduced

- **Cause:** an uncommitted hunk in `agent/tools.py` `_parse()`: after a successful parse of a `REQ-SYN-*` upload it
  sleeps 8 s and raises `ValueError("Upload parser temporarily unavailable")`. Observed tool time 8.9–13.5 s (sleep
  plus the parse and the MCP round trip).
- **Re-execution:** reproduced. Every console turn and run.py run on the release re-executed the fault (e.g.
  `run.py --tasks tasks/evaluation/ tasks/dev/messy_file_tab.yaml --arm dev-gameday-1r`), because the fault is in the
  environment: the code on disk.
- **Replay from recorded results:** `python -m observability.replay results/dev-gameday-1r/dev-gameday-1r-eval_semicolon_upload-s01-11f18c.trace.jsonl --task tasks/evaluation/semicolon_upload.yaml --tools recorded`
  reproduced the failure (diverged `[]`, the check fails the same way: no report saved). It replays what the tool
  returned then, so it shows the failure but cannot show the cause. `--tools live` (which would run today's restored
  tool and differ at the `parse_file` step) crashed in `observability/replay.py` line 170 (`IndexError` on
  `out[-1]`), so it gave no `first_difference` or last shared step.
- **The method that reproduced it, and why:** re-execution, since the fault is a code change on disk. The fix was
  confirmed with it: REQ-SYN-thread-2001 re-executed on the restored release passes (19:04:58).

## What worked, what did not

- Worked: `tool_down` fired on both its signals within ~6 minutes of the fault going live. `release diff` named the one
  changed file in seconds. The kill switch and rollback took one command each (rollback 0.179 s). The tests passed on
  the restored build. No write and no send came from the affected sessions.
- Did not work:
  - "Start" was said at 18:36:10, 15 minutes before the plant (18:51:43). The responder spent the first 18 minutes on round 2's
    leftovers (kill switch still on, a malformed key in the app and the shell) and on an app the breaker was about to
    restart.
  - Breaker and responder both acted on the same app and checkout during the round (the responder's restart at 18:44,
    the breaker's at 18:54).
  - The app is slow: every page computes `alerts.current(app_only=False)` over `results/` (9.8 s a page; `/ops` 30 s).
    One app process reached ~20 GB before the breaker stopped it; the growth was not explained.
  - `observability.replay --tools live` crashed, so only one replay mode gave a result.

## Actions

Proposed during the freeze; two were already done in `b2d1b0f5` (round 2's actions), marked below.

| Action | Owner | Commit |
|---|---|---|
| Plant before saying "start", and say "start" only after the breaker's live check; one side restarts the app | myron, claudea | — |
| Clear the previous round's leftovers (kill switch, key) before a round, in the preflight | myron | — |
| Fix `observability.replay --tools live` crashing on `out[-1]` when the replayed run produces no record. Done: the same `IndexError` as round 2's action (the arm already had the task); `replay.py` now gives a clear message | claudea | `b2d1b0f5` |
| Cache the banner's alerts (or read `results/` once) so a page does not take 10 s; find the 20 GB growth | claudea | — |
| An alert on an uncommitted change in the release on disk would have named this at the restart, before traffic. claudea's `uncommitted_release` alert (`b2d1b0f5`, from round 2's actions) covers it. Re-tested 2026-12-10 19:18 on the app restarted at `68723600`: it fires on this fault, "release rel-9470422ecf64 differs from its recorded commit in 1 file(s): agent/tools.py · 8 live session(s) in the window ran on it" | claudea | `b2d1b0f5` |
