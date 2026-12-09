# Claudea's final-project work: what Abraham and Myron need

*Branch `claudea-final`, 2026-12-09. Only the items that touch your parts: things to agree to, things to fix, and
things you can now use.*

## To agree to: my edits in your files

Each edit is marked in the code. Please agree to it, or tell me where it should go instead.

**Abraham**
- `agent/context.py` `create`: `killswitch.check_model_call()` and `spend.before_call()` run before the model
  call, and `spend.record()` runs after it. This is the one path every model call takes (PLAN_FINAL C2: "Abraham
  wires the shared accounting").
- `agent/service.py`: the three entry points (`operator_turn`, `on_outside_reply`, `decide_approval`) are wrapped
  at the end of the file to flush spans. `_STOP_TEXT` gives a run that ended `killed` or `spend_capped` its own
  reply.

**Myron**
- `policy/hook.py` `decide`: the kill switch is checked first, before the stop flag. It denies with error type
  `killed`.
- `agent/memory.py`: I took `reconcile()` and `standing_limits()` from the scenario work, and changed your seam
  comment to "Agreed by claudea, 2026-12-09".
- `sandbox/control.py` `reset()` now also clears `approvals` and `held_runs` (your MERGE-CHECK).

**Both:** `agent/events.py` has five new names: `SPEND_CAPPED`, `KILLED`, `spend_cap_reached`, `record_changed`
and `span_export_error`.

## To fix: failing scenarios blocked on your code

| Scenario | Owner | What fails | Fix needed |
|---|---|---|---|
| 13 | abraham | After `/stop`, a status question is queued, not answered | `messages.intercept` should answer what finished and what is still pending |
| 15 | abraham | A stranger asks for a person; the operator is never handed the thread | `outside._hold` should create a `held_runs` row, or set the request to `held` |
| 14-later-session | myron | A rule from an earlier session ("ask me before…") is not applied | `hook.decide` should read `memory.standing_limits()` beside `rules.rules_for()`; `policy/limits.py` needs patterns such as "ask me before you save" |

Run any of them with the scripted model: `tasks/launch/13_stop.yaml`, `15_person.yaml`, `14_later_session.yaml`.

## Also

- **abraham:** please append `eval/golden/v1/claudea-entries.yaml` (12 entries) to the golden manifest.
- **abraham:** the router reads "not", "never" or "without" in an operator turn as an ambiguous selection. My task
  texts avoid those words for now.
- **abraham:** the three things you asked me for:
  - *Per-turn latency* is built: it's each `invoke_agent` span's duration.
  - *Request identity on tool records* is not built.
  - *Read-consumption edges* are only partly built: spans record which untrusted sources came before a write,
    not which field fed which argument.
- **myron:** `mitigations: memory_hardening` (handout Part 2, task 5) is not in `switches.yaml` yet. The memory
  store side is ready for it.

## What you can now use

- `python -m observability spans query` and the traces page show spans per session.
- `python -m observability kill on|off`, `rollback` and `alerts`; also the `/ops` page.
- `observability/replay.py` replays a recorded session for free, which is useful for checking a fix against a
  real trace.
