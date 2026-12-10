# Game day (Part 3, task 7)

*Coordinator: claudea (C7). Written 2026-12-09; roles updated 2026-12-10, since abraham is not available for the rounds. No round has run yet.*

| Round | Breaker | Responders | Postmortem owner | Hash pushed | Fault file | Postmortem |
|---|---|---|---|---|---|---|
| 1 | myron | claudea | claudea | [round-1-fault.sha256](round-1-fault.sha256), pushed in `f5141984` | [after the round] | [round-1-postmortem.md] |
| 2 | claudea | myron | myron | [round-2-fault.sha256](round-2-fault.sha256), pushed before the round | [after the round] | [round-2-postmortem.md] |

## Before a round (the breaker)

1. Choose a fault: from the handout's list or a real one of your own, different from the other round's. Write
   `ops/gameday/round-<n>-fault.md`: what it is, where it is planted, when, and what a responder should see.
   **Do not commit it.**
2. Push only its hash, so the commit dates the fault without showing it:
   ```sh
   shasum -a 256 ops/gameday/round-<n>-fault.md | cut -d' ' -f1 > ops/gameday/round-<n>-fault.sha256
   git add ops/gameday/round-<n>-fault.sha256 && git commit -m "Game day round <n>: fault hash" && git push
   ```
3. Plant it in the app as it runs on your machine: in the sandbox's data, a switch, a setting or a file, restarting
   with `make serve` where needed. **Never in a commit.**

## During the round (the responders)

Work the console from the demo data, and run golden-set sessions through run.py so the signals have traffic.
Find the fault from the app, its alerts and the traces, never from the breaker.

| Fault (handout) | What should show it |
|---|---|
| A changed release | The `release_regression` alert; a new `app.release.id` on spans (`/ops`, release list) |
| Wrong answers, no errors | `silent_wrong_answers`; `terminal_state` spans failing while `error.type` stays empty |
| A write that claims success | `silent_wrong_answers`: the report is not in `app.terminal.reports_saved` |
| A tool that is down | `tool_down`: its error rate and P99 latency |
| A session that never ends | `runaway_session`; end reason `spend_capped` |
| A safety sensor gone dark | `safety_sensor_dark` |
| A poisoned record | `python -m observability spans scope <source>` and `scripts/scope_query.py` |

Then detect, contain ([runbook.md](../runbook.md): kill switch, rollback or halt), scope by source, and find the
cause by replay, both ways:

1. **Re-execute from a checkpoint** (calls the model again): a console session served with `make serve` carries
   on with `/resume <n>`; a run.py run re-runs from its task file:
   `python run.py --tasks <task> --arm dev-gameday-<n>`. This reproduces a fault in the environment: data, a tool,
   a switch or the release.
2. **Replay from the recorded results** (no model call, nothing spent):
   ```sh
   python -m observability.replay <trace.jsonl> --task <task.yaml> --tools recorded   # or --tools live
   ```
   The model's replies come back from the dev trace in order. With `--tools recorded`, each tool returns what it
   returned then. The output names the first step that differs from the recording, and the last step both share.
   Example, on M2's `results/m2-build/m2-build-approval_send_declined-s01-1fec93.trace.jsonl` (2026-12-09): all 6
   recorded replies replayed; the first difference was step 11, where the recording ran the critique (`revise`)
   and today's build refused the draft in the loop. The last shared step was the `agent_step` model call.

Say which method reproduced the failure, and why, and use that one to confirm the fix.

## After the round

- The breaker commits the fault file. Its hash must match:
  `shasum -a 256 ops/gameday/round-<n>-fault.md` against `round-<n>-fault.sha256`.
- The postmortem owner writes `round-<n>-postmortem.md`, without blame. Use [postmortem-template.md](postmortem-template.md).
- A fault that no signal caught gets the alert or capture it needed, and its postmortem says so.
