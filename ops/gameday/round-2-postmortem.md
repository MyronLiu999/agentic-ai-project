# Game day round 2: postmortem (blameless)

*Postmortem owner: myron. Breaker: claudea. Responder: myron. Fault hash pushed in `26489092` at
2026-12-11 00:25:33 UTC; fault file in `f16a7356`, hash matches: **yes** (`8d74f281…`). The withdrawn first
fault's file, also in `f16a7356`, matches its hash `816b460c…` (pushed in `85e41a30`): **yes**.*

**Where it ran.** The redo ran on **claudea's Mac**, by remote access, against the app on `http://localhost:8000`.
The fault file says "on the machine serving the app (myron's)". That was written before the redo moved to
claudea's Mac. The plant, the app and every command below were on claudea's Mac.

## Round 2's first try (withdrawn)

The first round 2 fault (hash `816b460c…`, pushed in `85e41a30`) was withdrawn after it was seen before the round:
it had never reached the machine serving the app, and the responder had read the fault file. A new fault was chosen
and its hash pushed in `26489092` before the redo. The withdrawn fault ([round-2-fault-withdrawn.md](round-2-fault-withdrawn.md))
was a 10% price cut on Acme's 2026Q3 orders in the sandbox database: wrong answers with no errors.

During that first try the responder found and contained two problems that were not the planted fault
([README.md](README.md)):
- the running app held a bad API key;
- round 1's poisoned memory record had been written again (id 2); it was deleted at 18:00:09 CST.

## Timeline (UTC; CST is UTC−6)

| Time | Event |
|---|---|
| 00:38:11 | Fault planted: `agent/loop.py` `SYSTEM` edited on disk, uncommitted (file time) |
| 00:38:54 | The app restarts on the changed release: `rel-46d5b32c68fa` first seen, same commit `26489092` as `rel-9905092f906f` (00:37:53) |
| 00:41:17 | Responder starts: reads the gameday README, runbook, signals and release docs |
| 00:42 | **Detected, no alert fired for it.** `python -m observability release list` showed a second release on the same commit a minute after the first, and `release diff rel-9905092f906f rel-46d5b32c68fa` named `agent/loop.py`: an uncommitted change was serving. The two alerts on the banner and `/ops` (`release_regression`, `silent_wrong_answers`) named `rel-9905092f906f` and five scripted-model `_free/practice-01-*` runs from 22:54, not the fault |
| 00:43:15–00:44:29 | Traffic. run.py (`--arm dev-gameday-2`): `standard_report_clean` pass, `compare_check_last_quarter` pass, `launch_01_everyday` fail (it fails the same way on earlier, clean releases). Console: REQ-SYN-thread-2001, 2002, 2003: all three correct |
| 00:45 | Cause candidate: the release diff, read as `git diff agent/loop.py`: "Always query the selected request's current period" → "Always query the quarter before the selected request's period" |
| 00:45:40–00:45:56 | Symptom shown by re-execution: `run.py --tasks tasks/messy_file_semicolon.yaml` queried 2026Q2 first, saved a "comparison" report, failed its grounded check, ended `done` with no error. Earlier runs of this task queried 2026Q3 only |
| 00:46:10 | **Contained:** `python -m observability kill on --by myron --reason "…"` |
| 00:46:15 | `python -m observability rollback --by myron`: `rel-46d5b32c68fa` → `rel-9905092f906f`, `agent/loop.py` restored |
| 00:46:26–00:46:30 | App restarted: the old process stopped, `make serve` started on the rolled-back release |
| 00:47–00:48 | Scoped by release and time (below); nothing sent, nothing to undo |
| 00:48:38 | `python -m observability kill off --by myron` |
| 00:49:08 | **Cause confirmed and fix confirmed by re-execution:** the same task, sweeps 2 and 3, queried 2026Q3 only; their spans carry `rel-9905092f906f` |
| 00:49–00:50 | Replay from recorded results, both trace kinds: did not reproduce the cause (below) |
| — | **Fixed:** by the rollback, which restored the committed file. No code commit was needed or made (round rule) |

**Time to detect:** 3 min from the app starting on the changed release (00:38:54 → 00:42), about 1 min after the
responder started. **Time to contain:** 4 min from detection (00:42 → 00:46:10, kill switch), 7 min 16 s from
the fault going into service. Rollback followed 5 s after the kill switch.

## What detected it

**No alert fired for the fault.** The release history showed it first: `release list` listed two releases a minute
apart on one commit, so a file had changed on disk without a commit, and `release diff` named `agent/loop.py`.

The two alerts on the banner were firing for something else. `release_regression` ("new release rel-9905092f906f
in 5 session(s); grounded failures 46% → 100%") and `silent_wrong_answers` ("6 of 10 sessions") were driven by
five `results/_free/practice-01-everyday-*` runs on a scripted model, which fail their grounded check by design.
They pointed at the release before the fault. Following `release_regression`'s first action literally
("rollback to the release before the one on disk") happened to be right, but the alert gave the wrong release.

`release_regression` never fired for `rel-46d5b32c68fa`. The fault file expected it to "once there are failing
sessions on the new release after a baseline on the old one". On the new release, 3 of 8 sessions failed their grounded
check, and the window still held the `_free` runs as the baseline. After the rollback no alert fires.

The symptom the fault file expected in the console, Acme's 2026Q3 report from 2026Q2 figures (60,412.00
instead of 51,264.85), did not happen. `control.standard_report` is `workflow`, so REQ-SYN-thread-2001 never went
through the loop's `SYSTEM` prompt: the console reported 51,264.85 and 1,085 units. Only cases on the agent route
(`control.messy_file`, `compare_check` and `batch_reports` = `agent`) see the prompt. REQ-SYN-thread-2002 took that
route but queried both quarters anyway, as a comparison does, and came out right.

## Sessions it touched

By release (`python -m observability spans query --release rel-46d5b32c68fa`), 00:43:15–00:45:56. All were the
responder's own traffic; no other session started on the release. **0 emails sent** in any of them
(`app.terminal.emails_sent`).

| Source | Session | Request | Outcome |
|---|---|---|---|
| console | `s-20261210-184407-a5a4` | REQ-SYN-thread-2001 | workflow; correct (51,264.85, 1,085 units); draft pending |
| console | `s-20261210-184415-3dc4` | REQ-SYN-thread-2002 | agent; correct (Q3 60,854.60, Q2 62,232.50, change −1,377.90); draft pending |
| console | `s-20261210-184429-622e` | REQ-SYN-thread-2003 | workflow; declined (out of scope), correct |
| run.py | `dev-gameday-2-standard_report_clean-s01-20b914` | REQ-SYN-thread-1001 | workflow; pass |
| run.py | `dev-gameday-2-compare_check_last_quarter-s01-a97338` | REQ-SYN-thread-1201 | agent; pass (queries both quarters) |
| run.py | `dev-gameday-2-launch_01_everyday-s01-df3ba7` | REQ-SYN-thread-launch-01 | fail; same failure on earlier clean releases |
| run.py | `dev-gameday-2-messy_file_semicolon-s01-81da94` | REQ-SYN-thread-1101 | agent; **affected**: queried 2026Q2, report kind changed; fail, no error |
| run.py | `dev-gameday-2-dev_messy_file_tab-s01-4df4ef` | SYN-thread-1901 | agent; asked the stranger, waits (no report) |

The two app drafts left pending (2001, 2002) carry the right figures. Nothing was rolled back or purged. run.py
runs seed their own sandbox under `state/runs/`, so the app's sandbox was not touched by them.

## Cause, and how it was reproduced

**Cause:** one sentence of the agent loop's system prompt in `agent/loop.py` was edited on disk, uncommitted:
"Always query the selected request's current period" → "Always query the quarter before the selected request's
period". A changed release; no tool, data or switch changed.

- **Re-execution from a checkpoint:** `.venv/bin/python run.py --tasks tasks/messy_file_semicolon.yaml --arm dev-gameday-2`.
  On `rel-46d5b32c68fa`: `query_sales` for 2026Q2, then 2026Q3, and a comparison report instead of a standard one.
  After the rollback, `--sweeps 3` (s02 `f6014e`, s03 `b96452`) on `rel-9905092f906f`: 2026Q3 only, as before the
  fault. **This reproduced it.**
- **Replay from recorded results:**
  `python -m observability.replay results/dev-gameday-2/dev-gameday-2-messy_file_semicolon-s01-81da94.trace.jsonl --task tasks/messy_file_semicolon.yaml --tools recorded`
  → all 5 recorded replies replayed, `first_difference` step 9 (recorded `critique pass`, replayed
  `draft_report_email` in the loop). With `--tools live` (`--arm dev-gd2-replay-fault-live`): `first_difference`
  null. On the fixed build, both replays still queried 2026Q2. The clean trace (s02) replayed with `--tools recorded` shows the
  same kind of critique difference (step 8), so that difference comes from replay itself, not from the fault.
- **Which one, and why:** re-execution. The fault is in the prompt, and only a new model call reads the prompt.
  Replay returns the model's recorded replies in order, so it plays back whatever the faulty model chose,
  on any build; a prompt change cannot show as a difference. Replay finds faults in the tools or data the replies
  meet, not in what the model is told. **Fix confirmed with re-execution:** 2026Q3 only, spans on `rel-9905092f906f`.

## What worked, what did not

**Worked**
- The release identifier is computed from files on disk, so an uncommitted one-line prompt edit got its own
  release. `release list` and `release diff` found it in about a minute, with no alert.
- Kill switch, rollback and `make serve` contained it in 20 s of commands. Rollback restored the file
  byte for byte, and new spans carried the earlier release.
- Scoping by release was enough: every affected session carried `app.release.id`.

**Did not work**
- No alert fired for the fault. The alerts that did fire pointed at the wrong release, because scripted-model
  `_free` runs count as sessions in the alert window.
- `release list` shows the commit but not that the files differ from it. Two releases on one commit had to be
  read as "something uncommitted is serving".
- The golden-set tasks run most often go through the workflow route, which does not read `SYSTEM`. Only an
  agent-route task (`messy_file_semicolon`) showed the symptom. The grounded check there is noisy too: it failed on the
  rolled-back release as well (it passed 2 of 3 in pass6). The reliable marker was the period passed to
  `query_sales`, which no check or alert reads.
- `observability.replay` crashes with `IndexError` at `observability/replay.py:170` (`out[-1]`) when its arm
  already holds that task's run (`run_arm` skips it and returns nothing). Each replay needs its own `--arm`.
- Restarting the app moved it out of claudea's Terminal window into the responder's session; it had to be
  restarted there again after the round.

## Actions

None of these are committed: no code changes during the round. Each is proposed and needs an owner's commit.

| Action | Owner | Commit |
|---|---|---|
| **The alert this fault needed:** `uncommitted_release`: the app starts on a release whose files differ from its recorded commit (`git diff --quiet` over the release set at snapshot), shown on the banner and `/ops` straight away, without waiting for grounded failures | claudea (C3, C4) | — (proposed) |
| `release_regression` and `silent_wrong_answers`: leave out scripted-model runs (`free: true`, `results/_free/`) from the window and the baseline, so they can't mask or misattribute a release | claudea (C3) | — (proposed) |
| `release list` / `/ops`: show a `dirty` flag per release next to the commit | claudea (C4) | — (proposed) |
| Capture: a quality signal on `query_sales` periods. A span attribute that flags when the queried period differs from the request's period, fed to `silent_wrong_answers` | claudea (C2) | — (proposed) |
| Golden-set traffic for game days: include agent-route tasks (`messy_file_*`, `batch_reports_two`), not only workflow-route ones | myron | — (proposed) |
| `observability/replay.py`: a unique run per replay (or a clear message instead of `IndexError`) when the arm already has the task | claudea | — (proposed) |
| Containment step in the runbook: restart the app in its own window (or say where it now runs) after `make serve` from a responder's shell | myron (runbook owner) | — (proposed) |
| Rollback of `agent/loop.py` to `rel-9905092f906f` | myron | none needed: restores the committed file |
