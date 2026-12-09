# Architecture: the seven layers

*Owner: claudea (report section 2). Written 2026-12-09. A layer counts only if code holds it. One held only by a
sentence in a prompt is empty.*

| Layer (Lecture 1, slides 44–48) | What holds it | Where it is enforced |
|---|---|---|
| Model | gpt-4o-mini through an OpenAI-compatible API, named in one place; prices in one place | `settings.yaml`, `pricing.yaml`, `harness/backends.py` |
| Harness | Our own loop, router, plan executor and fixed workflows; every model call is assembled within a budget | `agent/loop.py`, `agent/router.py`, `agent/plan.py`, `agent/workflows.py`, `agent/context.py` |
| Tools | One registry: validation, the write key, the hook, the call record, then our own MCP server | `agent/registry.py`, `agent/tools.py`, `mcp_server/` |
| Memory and state | Checkpoints and journal; sandbox data; memory store with provenance; the channel's threads | `sandbox/control.py`, `sandbox/memory.py`, `agent/memory.py`, `channel/` |
| Control and policy | The hook on every call: kill switch first, then the stop, then the action class; stated limits parsed by code; approvals; the spend cap | `policy/hook.py`, `policy/autonomy.yaml`, `policy/limits.py`, `agent/approvals.py`, `observability/spend.py` |
| Observability | OTel spans per session, the release ID on every span, alerts, the kill switch and rollback | `observability/`, `app/templates/ops.html`, [ops/](ops/README.md) |
| Evaluation | Checks that read the sandbox, never the agent's reply; the golden set, judge and metrics | `checks/`, `harness/runner.py`, `eval/` |

**The one path.** The app and `run.py` reach the agent only through `agent/service.py`: `operator_turn` (console),
`on_outside_reply` (outside channel) and `decide_approval` (approvals page). Every tool call goes through
`agent/registry.py` and `policy/hook.py`. `make check`'s one-path check and `tests/test_one_path.py` fail
otherwise.

The full section, with the durability boundary, the abstraction and the topology, is in the report
(`docs/report.md` §2; draft in `docs/drafts/report-claudea.md`).
