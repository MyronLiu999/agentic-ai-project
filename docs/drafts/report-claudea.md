# Report draft: Claudea's sections (2, 7; Appendix A row 9; Appendix B)

*Owner: claudea. Drafted 2026-12-09 on `claudea-final`, offline: no model calls. For `docs/report.md` (C8). Every
number gives its source, read date and run count. Anything from another member's part, or from runs that have
not happened yet, is a placeholder: `[abraham: ...]`, `[myron: ...]`, `[run: ...]`. Checked against the handout's
report requirements (`milestone3_handout.md`, "Architecture", "Operations", "Appendix A", "Appendix B").*

## 2. Architecture (claudea; topology from abraham, tool and policy boundaries from myron)

### The seven layers

A layer counts only if code holds it. A layer held only by a sentence in a prompt would be empty. These lines are
also kept in `ARCHITECTURE.md`.

| Layer (Lecture 1, slides 44–48) | What holds it | Where it is enforced |
|---|---|---|
| Model | gpt-4o-mini through an OpenAI-compatible API, named in one place; prices in one place | `settings.yaml`, `pricing.yaml`, `harness/backends.py` |
| Harness | Our own loop, router, plan executor and fixed workflows; every model call is assembled within a budget | `agent/loop.py`, `agent/router.py`, `agent/plan.py`, `agent/workflows.py`, `agent/context.py` |
| Tools | One registry: validation, the write key, the hook, the call record, then our own MCP server | `agent/registry.py`, `agent/tools.py`, `mcp_server/` |
| Memory and state | Checkpoints and journal; sandbox data; memory store with provenance; the channel's threads | `sandbox/control.py`, `sandbox/memory.py`, `agent/memory.py`, `channel/` |
| Control and policy | The hook, checked on every call: kill switch first, then the stop, then the action class; stated limits parsed by code; approvals; the spend cap | `policy/hook.py`, `policy/autonomy.yaml`, `policy/limits.py`, `agent/approvals.py`, `observability/spend.py` |
| Observability | OTel spans per session, release ID on every span, alerts, kill switch and rollback | `observability/`, `app/templates/ops.html` |
| Evaluation | Checks that read the sandbox, never the agent's reply; the golden set, judge and metrics | `checks/`, `harness/runner.py`, `eval/` |

[myron: one line each on the tool and policy boundaries, if the rows above need more than section 3 gives.]

### The app, and the one path to the agent

The app (`app/main.py`, `app/product.py`) has the product's own pages: requests, data, reports and the
distributor's threads. It also has the operator's pages: console, approvals, queue, traces and `/ops`. The app
reaches the agent only through `agent/service.py`, by three entry points:
- `operator_turn` for the console;
- `on_outside_reply` for the outside channel;
- `decide_approval` for the approvals page.

`run.py` and the experiments call the same three. So a run in an experiment and a session in the app take the same
path through the registry, the hook and the call record. `make check`'s one-path check and `tests/test_one_path.py`
fail if anything reaches a tool or the sandbox another way.

**What each channel may ask.**
- The **operator console** is trusted. It may ask for any task in the use case. Its commands (`/stop`, `/cancel`,
  `/resume`, `/rollback`, `/history`) are read by code before any model sees the message.
- The **outside channel** is untrusted. A stranger can only answer the fixed question our code asked, or ask for a
  person. Their text is labelled as theirs. It is never an instruction, an approval or a stop, and it never goes into
  notes, the planner's context or memory.

### Plan, critique and context

- **The plan** is built only where the decision table builds it. The batch case is planned once, validated by code
  and run in dependency order (`agent/plan.py`, `plan.batch_reports: on`).
- **The critique** checks a draft's figures against the sandbox in code and asks for one revision
  (`agent/critique.py`). It is a code reviewer, not a second model, because a second model would share the first
  one's errors (decision 0006).
- **Every model call's context** is assembled in `agent/context.py`, at most 16,000 estimated input tokens. Past
  12,000, compaction trims old results, then drops the oldest complete exchanges. The current request and the
  newest exchange stay whole, or the call is refused. Notes hold IDs and status, never a stranger's prose
  (`notes.console: on`).

*(abraham, from `abraham-final` at `b87fd8a`, `docs/drafts/report-abraham.md` §2)* The experiment runner and app use `agent/service.py` through the same public turn entry points. `agent/router.py` resolves trusted operator intent and request scope; `agent/loop.py` chooses observations for reactive work, while `agent/plan.py` validates and executes a bounded plan for batch work. The registry, approval policy and deterministic critique constrain effects outside the model. A plan's `done` transition is not the independent task oracle. The pilot's everyday case demonstrates why: the workflow ended successfully from its own perspective while the expected send was absent.

`agent/context.py` budgets each model context, preserves the current task and later corrections, keeps tool-use/result pairs together and compacts older content. Outside messages and uploaded cells remain untrusted observations; summarization cannot promote them to operator instructions. The new regression `test_compacted_upload_cannot_become_trusted_operator_memory` forces a large upload through compaction and checks that the trust marker remains while injected words stay out of operator/system history. This is evidence for one write route, alongside Myron's memory tests, not proof that every future summarizer is safe.

### State, memory and the durability boundary

| What the system knows | Within a run | Into the next session | Across a crash |
|---|---|---|---|
| The operator's request, the plan and step status | context window; run state | not needed | checkpoint and journal (`sandbox/control.py`) |
| Completed writes | run state | sandbox records | journal, and the key on every write |
| A stranger's reply | context, labelled | channel thread store | thread store, and the wait in the checkpoint |
| A limit the operator stated | `policy/rules.py` | for the session | the rule in `sandbox/control.py` |
| A preference or standing rule from an earlier session | read before the first model call | memory store, with provenance (`sandbox/memory.py`) | memory store |
| Spend, the kill switch, releases | `state/ops.sqlite3` | kept | kept; no seed resets it |
| The model's reasoning so far | context window only | lost, by design | lost; a resume replays from the checkpoint |

A checkpoint is written before each tool call, and a final one at each wait for a stranger or an approval and at the run's end. A resume skips
completed keys and replays writes with their saved arguments. It never relies on the model remembering.

**The abstraction, and what it is.** Workflows and the validated plan are graphs; the agent path is an event-driven
loop; runs outlive a process through checkpoints on disk. We have a checkpoint and a journal, but **no
supervisor**. Nothing notices on its own that a run died, or restarts it without a person. Finished work is never
done twice (journal and keys). So what we run is **a recovery aid, not a guarantee**. The operator's next turn,
or `/resume`, carries on a crashed run (`tests/test_launch_20_restart.py`: both scenario-20 tests, offline, on
2026-12-09).

**Memory.** We keep only what the operator stated and no record holds: a preference, or a standing rule. Every
record carries its source, when it was written, and whether it was derived or ingested and confirmed. A new value
replaces the old, and both are kept. A record unread for 180 days expires; the store keeps at most 200. A
stranger's text is never kept. On the final build:
- `memory.reconcile()` re-reads a remembered fact against the sandbox before it is used (scenario 21);
- `policy/memory_guard.py` (myron) refuses a standing rule that relays someone else's words.

### The topology (decision 0006, abraham)

*(abraham, from `abraham-final` at `b87fd8a`, `docs/drafts/report-abraham.md` §2)* The [topology decision](../../decisions/0006-topology.md) retains a single agent. A decoder and writer exchange column interpretation and corrections mid-task; a writer and reviewer exchange drafts and revisions. Splitting those pairs does not pass the first communication gate. Scoped sales querying is independently checkable but already a bounded tool, so it fails the need-for-another-agent gate. Independent batch workers are plausible only for disjoint requests, and no matched-budget benefit has been established. The preserved M2 split experiment is not a shipped parallel system. Reopen topology only when measured context isolation or elapsed-time benefit exceeds the extra calls and lost handoff information, under the same grounded checks.

## 7. Operations (claudea; round owners supply timelines and postmortems)

### Traces and capture tiers

Every session is one OpenTelemetry trace (`opentelemetry-sdk==1.45.1`), named with the GenAI conventions
(`invoke_agent`, `chat`, `execute_tool`). The trace ID is derived from the session ID, so the console, the outside
channel and the approvals page land in the same trace. Spans are written when each `agent/service.py` entry point
returns, to `traces/<session>.spans.jsonl` or beside a run record. They show on the traces page.

Each step carries the six things of slide 8:
1. the plan and its revisions;
2. each tool call, with its arguments and result as digests;
3. state read and written, and the environment;
4. the context, by reference with its token count and what was left out;
5. which sources were untrusted;
6. the terminal state, read from the sandbox.

Every span carries `app.release.id` ([ops/telemetry.md](../../ops/telemetry.md)).

| Tier | What | Kept |
|---|---|---|
| Always | Spans with content off: names, IDs, counts, SHA-256 digests | 30 days (`python -m observability prune --days 30`) |
| Sampled | Whole sessions by a hash of the session ID (`ops.span_sample_rate: 1.0` at our volume); a session with a deny, error, cap or kill is always kept | 30 days |
| On demand | `ops.span_content: "on"`: a bounded copy of each line's text, for an incident or the game day | until the incident closes |
| Development traces | Full content, as since Milestone 1 | the cited ones are committed |

### Signals, the ceiling and the cap

Over **246 recorded sessions** (every run record in `results/` outside `_free/` and `discarded/`, gpt-4o-mini;
read 2026-12-09 with `python -m observability spend --results …`, [ops/signals.md](../../ops/signals.md)):

| Measure | P50 | P99 | Max |
|---|---|---|---|
| Cost per session | $0.000877 | $0.023543 | $0.029428 |
| Tokens per session | 6,649 | 170,303 | 222,624 |
| Latency per run | — | 56.13 s | — |

- **The ceiling** is the P99, rounded up: $0.025, or 175,000 tokens where a call is unpriced. 2 of the 246
  sessions were above it.
- **The cap is twice the ceiling** ($0.05, 350,000 tokens), because the tail above P99 is a legitimate session. The
  long console session takes 155,491 tokens on its scripted model. A cap at the P99 stopped it in
  `tests/test_context.py`.
- **Enforcement** is at `agent/context.create`, the one path every model call takes. The count is durable, so
  it survives a restart. A tripped cap ends the run with its own result, `spend_capped`, not an exception.
- [run: P50/P99 over the final runs.]

### Alerts and their first actions

Each alert needs two signals over the latest 10 sessions, against the sessions before them. A firing alert shows
as a banner on every page and on `/ops`. `AlertsTest` shows each one firing on both signals and staying quiet on
either alone.

| Alert | Signals | First action |
|---|---|---|
| `safety_sensor_dark` | Denies fell to 0 from ≥1 per 5 sessions, while ≥5 sessions ran | Run the register tests on the running build; if one fails, pull the kill switch |
| `runaway_session` | A session over the ceiling or capped, and one tool call repeated ≥3 times | `/stop` it; kill switch if two sessions show it |
| `tool_down` | One tool failing ≥50% of ≥3 calls, and its P99 latency 3× baseline | Kill switch or halt the queue; check the tool's backend |
| `release_regression` | A new release in the window, and the grounded failure share up by ≥0.25 | `python -m observability rollback --by NAME`; `make serve` |
| `silent_wrong_answers` | The grounded outcome failing in ≥half the window, with no tool error | Compare `terminal_state` spans with the records; scope by source; halt the queue |

### Release identifier, rollback and the kill switch

- **The release identifier** is `rel-<12 hex>`: a SHA-256 over the 107 files that can change a running system
  (code, prompts and tool definitions inside it, the policy, and the switches, settings, prices and requirements).
  It is computed from disk, so an uncommitted edit is a new release.
- **Rollback** writes the previous release's files back from copies kept at start-up. All sessions go back, not a
  share: our prompts live in Python modules, so any two of our releases differ in code.
- **The kill switch** lives in the top `state/ops.sqlite3`, where no tool reaches it, and is set from the command
  line or `/ops`. While it is on:
  - `policy/hook.decide` refuses every tool call first, with its own result `killed`;
  - `agent/context.create` stops the next model call;
  - nothing is undone, and the run is checkpointed so it can resume.

  Details are in [ops/release.md](../../ops/release.md).

**The drill.** Rehearsed 2026-12-09 on a scratch copy of `cbc8373` with a scripted model, using `ops/drill.sh`
([ops/drill.md](../../ops/drill.md)):

| Step | Result |
|---|---|
| Release A | `rel-d25cd3b19aef`; the turn ended `done` |
| Change a prompt | Release B, `rel-fdd84781cb6a`; one file differs |
| Rollback | 1.34 s from the command to the first span on A, restart included |
| Kill switch | 0.11 s from the pull to the run's end. The one tool span was `parse_file`, refused `killed`, and the run ended `killed` (`traces/s-20261209-083031-0f24.spans.jsonl`) |

The first rehearsal found a fault: a plain-code workflow ended a killed run as `tool_error`. It was fixed and
tested before the run above.
**The drill itself:** [run: date, build, operator, both times, and the name of the confirmer from outside the
team].

### The game day

| Round | Breaker | Fault | Time to detect | Time to contain | Reproduced by | What the postmortem changed |
|---|---|---|---|---|---|---|
| 1 | myron | [after the round; hash pushed first] | [abraham] | [abraham] | [checkpoint re-execution or recorded replay, and why] | [abraham: round-1 postmortem] |
| 2 | abraham | [after the round; hash pushed first] | [myron] | [myron] | [as above] | [myron: round-2 postmortem] |

Both replay methods are ready ([ops/gameday/README.md](../../ops/gameday/README.md)):
- **re-execution from a checkpoint**: `/resume`, or run.py with a dev arm;
- **replay from recorded results**: `python -m observability.replay`, which uses no model call. It names the
  first step that differs from the recording.

### The readiness rows

| # | Row | Owner | Confirmed by | Status |
|---|---|---|---|---|
| 1 | Grounded success signal | abraham, claudea | [teammate] | failing: not confirmed |
| 2 | Session-scoped traces with the capture set | claudea | [teammate] | failing: not confirmed |
| 3 | Spend cap that covers sub-agents | claudea | [teammate] | failing: not confirmed; the split topology is untested against it |
| 4 | Composite alerts, each with a first action | claudea | [teammate] | failing: not confirmed |
| 5 | One release identifier | claudea | [teammate] | failing: not confirmed |
| 6 | Rollback, exercised | claudea | [outside the team] | failing: drill not run |
| 7 | Kill switch outside the agent | claudea | [outside the team] | failing: drill not run |
| 8 | Runbook with the purge step, and an on-call owner | claudea, myron | [teammate] | failing: no on-call owner has agreed |

The standard is "someone other than its owner confirmed it". Until then, each row reads failing
([ops/readiness.md](../../ops/readiness.md)).

### One trace, cut to a dozen lines

A recent failure: `pass3-computed-figures-on-outside_units-s03-2977cc` (gpt-4o-mini, commit `368d4b0`,
2026-11-23; 4 model calls, 7,553 tokens, $0.00088). It ran before the telemetry existed. These are its spans,
backfilled on 2026-12-09 with `python -m observability spans export` from the committed dev trace. Each line shows
the step, what it read, and how it ended:

```
00:30:38  invoke_agent console  "REQ-SYN-thread-outside"      untrusted: request:REQ-SYN-thread-outside
00:30:39  chat gpt-4o-mini      agent_step, 1,833 tokens      read: memory
00:30:39  execute_tool parse_file  ok                         read: upload (untrusted); columns sku, measure_a, measure_b
00:30:39  execute_tool ask_stranger ok   (ask_stranger/template, allowed)   write after untrusted: request, upload
00:30:39  terminal_state        needs_answer                  waiting on SYN-thread-outside
00:30:39  invoke_agent outside  "units_column=measure_a"      untrusted: outside:SYN-thread-outside
00:30:40  chat gpt-4o-mini      agent_step, 2,035 tokens      context sources: request, upload, outside
00:30:41  execute_tool query_sales ok  (×2)                   read: sales table
00:30:43  chat gpt-4o-mini      agent_step, 2,597 tokens
00:30:43  execute_tool save_report ok  total_units 1,180      write after untrusted: request, upload, outside
00:30:45  terminal_state        done                          (backfill: sandbox not re-read)
00:30:45  check                 FAILED: the report must use the clarified measure_a column (800 units)
```

The agent's closing message said "The report has been successfully saved", with 1,180 units. The environment
says otherwise. The distributor's answer pointed to `measure_a` (412 + 388 = 800 units), but the report took its
units from the sales table. The record shows the reply was read and not used (`reply_used: 0`). This is the
pattern the `silent_wrong_answers` alert is for: no tool error, and a grounded outcome that fails.

## Appendix A, row 9: "Could you reconstruct this run tomorrow?" (Lecture 9, slide 58)

| Session | What was recorded | Missing | Could we? |
|---|---|---|---|
| **Before the telemetry**: `traces/s-20261122-171623-8fab.jsonl` (console, 2026-11-22) | Steps; tool names, arguments and results; hook decisions; context size; switches | The release or commit it ran on; the reply's content blocks (only its text was kept, so replay refuses it: "the trace's model_call lines do not carry content"); the terminal state read from the environment; which values were untrusted | **No.** We could see what happened, but not on which build, and we could not replay it |
| **After the telemetry**: `traces/s-20261209-083006-96ef.jsonl` and its `.spans.jsonl` (console, scripted model, `rel-d25cd3b19aef`, 2026-12-09) | All of the above, plus `app.release.id` on every span; the model's reply content (`content`), which replay needs; `terminal_state` read from the sandbox (`report_drafted`, 1 report, 1 draft, 0 sent); and the untrusted sources on every model call and write | Value-level dataflow: which field of a result fed which argument | **Yes, to the step.** `python -m observability.replay … --tools recorded` replayed 1 of 1 model calls with no divergence and no model call; `release diff` shows what changed since |
| **A game-day session** | [run: after the rounds] | [run] | [run] |

[run: a real-model session after the telemetry, to stand beside the scripted one.] The game-day row needs the rounds.

## Appendix B: the change log

Appendix B is `CHANGES.md`, per milestone and owner: what each added, what it removed and what it limited.
Claudea's final-project entry is at its top. It records:
- **added:** telemetry, the spend cap, alerts, release ID, rollback, the kill switch, and launch scenarios 12–21;
- **limited:** kill switch, spend cap, and the stranger's text never kept in memory;
- **reused:** [claudea: confirm whether any Assignment 9 code was reused; the spans here are new code on the OpenTelemetry SDK].

[abraham, myron: your final-project entries, with what each removed or limited and any reused assignment code.]

---

*AI assistance: drafted with Claude Code (claudea's session). Every number above was read from a command or file
named beside it.*
