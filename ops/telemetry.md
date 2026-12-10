# Telemetry: spans, capture tiers and retention (Part 3, tasks 1–2)

*Owner: claudea (C1). Written 2026-12-09. Code: `observability/spans.py`; tests: `tests/test_observability.py`.*

## What is emitted

The spans are OpenTelemetry spans (`opentelemetry-sdk==1.45.1`, `requirements.txt`). They are named and attributed
with the GenAI semantic conventions where one applies: `invoke_agent <channel>`, `chat <model>`, `execute_tool <tool>`,
and `gen_ai.*` attributes. A small exporter of our own writes them one JSON object per line:

- an app session: `traces/<session_id>.spans.jsonl`, listed with its session on the traces page
  (`/traces/session/<id>`, "Spans" table);
- a run.py run: `results/<arm>/<run_id>.spans.jsonl`, beside the run record (`/traces/run/<arm>/<run_id>`).

**One session is one OTel trace.** The trace ID is derived from the session ID, so every turn of a session is in
the same trace: console, outside channel and the approvals page alike. Each turn is a root span with a child per
step. Spans are written when each `agent/service.py` entry point returns (`operator_turn`, `on_outside_reply`,
`decide_approval`), from the trace lines written since the last flush. A flush that fails never fails the turn;
it is recorded as a `span_export_error` line instead.

## The six things per step (slide 8), and where each is

| # | Recorded | Span and attributes |
|---|---|---|
| 1 | The plan and every revision | `plan` spans: `app.plan.version`, `app.plan.revision`, `app.plan.steps`, `app.plan.sha256`; `plan_diff` events (e.g. scenario 17's skipped steps) |
| 2 | Each tool call: name, arguments, result, latency, error | `execute_tool <name>`: `gen_ai.tool.name`, `gen_ai.tool.call.id`, `app.tool.args.keys` + `app.tool.args.sha256`, `app.tool.result.sha256`, `app.tool.outcome`, `app.tool.attempts`, `app.latency_s` (start = end − latency), `error.type`, `app.error.kind`, span status ERROR |
| 3 | State read and written, and the environment | `app.state.read` / `app.state.write` (+ `app.state.write.key`) on tool spans; `run_checkpoint`/`final_checkpoint` (`app.state.write=checkpoint`) and `memory_read`/`memory_write` spans; every turn span carries `app.environment.backend`, `.model`, `.sandbox` (app or run) and `.state_dir`, and run spans carry `app.run.task/arm/sweep` |
| 4 | The context of each model call | `chat` spans: `app.context.ref` (the dev trace's `context` line, file and line number), `app.context.tokens`, `.budget`, `.left_out`, plus `gen_ai.usage.*`, `app.purpose` and `app.cost_usd`. **By reference, not in full.** |
| 5 | Which values came from untrusted input | `app.untrusted` + `app.untrusted.source` on the outside channel's turn (`outside:<thread>`), on a `parse_file` result (`upload:<request>`) and on memory read from a stranger (`memory:stranger`); `app.context.untrusted_sources` on every model call (the stranger's request is `request:<id>`); `app.dataflow.after_untrusted` on every write that followed an untrusted read |
| 6 | The terminal state, read from the environment | `terminal_state`: `app.end_reason` and, read from the sandbox when the turn ends, `app.terminal.request_status`, `.reports_saved`, `.email_drafts`, `.emails_sent`. For run.py runs the grounded check's verdict is in the record and in the `harness run_end` span of the backfill |

**On every span:** `app.release.id` (and the resource's `service.version`), `app.session.id`, `app.run.id` for a
run, and `app.trace.ref`, which points to the development-trace line the span came from.

**Not captured, and why:**
- The bytes of each assembled context. Only a reference, the token count and what was left out are kept; the dev
  trace keeps the messages.
- The model's hidden reasoning: gpt-4o-mini's API returns none.
- Value-level dataflow inside a tool's result. We record which sources a run had read before each write, not
  which field of a result fed which argument. Abraham's [observed read-use tracking](../eval/README.md#metrics-and-their-limits)
  separately records code consumers and admitted model inputs; it does not establish field-level dataflow or hidden model reasoning.
- The reply and `run_end` lines the harness writes after an entry point returns. They are exported with the next
  flush of that session, or by a backfill, `python -m observability spans export <trace>`. The last turn of a
  run.py run therefore has no reply span until a backfill.

## Capture tiers (task 2)

| Tier | What | Kept | Who may see content |
|---|---|---|---|
| Always | Spans of every session. Content off: names, IDs, counts, SHA-256 digests; never message, prompt or tool-result text | 30 days (`python -m observability prune --days 30`) | No content in this tier; anyone on the team may read it |
| Sampled | At `ops.span_sample_rate` (1.0 now, our volume is small): whole sessions kept or dropped by a hash of the session ID, never single spans. A session with a deny, an error, a capped spend or the kill switch is kept from that turn on at any rate | 30 days | As above |
| On demand | `ops.span_content: "on"` adds a bounded copy (2,000 characters) of each line's text, e.g. during an incident or a game day | Until the incident closes, then pruned | The on-call owner and the operator of that session |
| Development traces | `traces/<session>.jsonl`, `results/<arm>/<run>.trace.jsonl`: content in full, as since Milestone 1 | Always kept. Those the report cites are committed | The team (synthetic data only) |
