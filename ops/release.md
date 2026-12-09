# Release identifier, rollback and the kill switch (Part 3, task 4)

*Owner: claudea (C4). Written 2026-12-09. Code: `observability/release.py`, `observability/killswitch.py`.*

## The release identifier

`rel-<12 hex>` is a SHA-256 over the path and content of **every file a release can change**:
- all running code: `agent/`, `policy/`, `sandbox/`, `app/` with its templates, `harness/`, `channel/`,
  `mcp_server/`, `observability/` and `run.py`. Our prompts and tool definitions live as text in `agent/` modules
  (`agent/loop.py`, `agent/workflows.py`, `agent/tools.py`), so they are inside it;
- the policy, `policy/autonomy.yaml`;
- what is read at start-up: `switches.yaml`, `settings.yaml`, `pricing.yaml` and `requirements.txt`.

It is computed from the files on disk, not from git, so an edit nobody committed is a new release (tested in
`ReleaseTest.test_the_identifier_covers…`). Left out: what cannot change a running system (`tests/`, `tasks/`,
`checks/`, `eval/`, `scripts/`) and everything `make check` counts as non-code (`results/`, `traces/`, `docs/`,
`ops/`, …). On 2026-12-09 the release set held 107 files.

The app records the release it starts on, with a copy of each file, in `state/ops.sqlite3` and `state/releases/`.
Every span carries the release it ran on. `python -m observability release` shows the release on disk now,
`release list` every release seen, and `release diff A B` what two releases differ in.

## Rollback

```sh
python -m observability rollback --by NAME           # to the release first seen before the one on disk
python -m observability rollback --by NAME --to rel-…
make serve                                           # switches and settings are read at start-up
python -m observability spans query --release rel-… --since <ISO time of the rollback>
```

Rollback writes the target release's files back from the copies kept at start-up, removes files the target did not
have, and records a `rollback` event (`release list`). It refuses, changing nothing, when an earlier release has no
kept copy.

**A share of sessions, or all of them.** The handout allows a share of sessions only where two releases differ in
our own files alone: prompts or tool definitions. Ours live inside Python modules, so any two of our releases
differ in code, and rollback sends every session to the previous release. The query above shows that new spans
carry it (tested: `ReleaseTest.test_rollback_writes_the_previous_release_back_and_new_spans_carry_it`).

## The kill switch

```sh
python -m observability kill on --by NAME --reason "…"    # or the app's /ops page
python -m observability kill status
python -m observability kill off --by NAME
```

**Outside the agent.** It lives in the top state folder's `state/ops.sqlite3`. No tool reads or writes that file,
and no seed resets it. It is set by a command or by a page the agent has no tool for. Because it is the top state
folder, one pull reaches the app and every run.py run beneath it (`state/runs/…`).

While it is engaged:
- **`policy/hook.decide` refuses every tool call first**, before the stop flag. The refusal has its own result:
  error type `killed`, kind `permanent`, `retry: false`, outcome `denied`, attempts 0. The registry never retries
  a denied call.
- **`agent/context.create` raises before any further model call**, so the run ends with end reason `killed`
  instead of the model getting another turn to try again. The reply says the kill switch is engaged.
- Nothing is undone. Completed writes stay, and a run it ends is checkpointed like a stop, so `/resume` can carry
  it on once the switch is released.
- A banner shows it on every page.

Tested in `KillSwitchTest`: refusal through the real registry, a run that ends `killed` with no effect, run.py
reach, and the app's page. The timed drill is recorded in [drill.md](drill.md).
