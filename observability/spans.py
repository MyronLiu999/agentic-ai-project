"""Session-scoped spans (final project, Part 3 task 1; owner: claudea, C1).

    flush(trace=None, *, live=True) -> int   turn the trace lines written since the last flush into spans
    instrument(fn, channel)                  wrap a service entry point so each call ends with a flush
    export(trace_path, release_id=None)      every span of a finished trace (a backfill names its release)
    read(spans_path) -> list[dict]           the spans of one file
    spans_path(trace_path) -> Path           traces/<s>.jsonl -> traces/<s>.spans.jsonl;
                                             results/<arm>/<run>.trace.jsonl -> results/<arm>/<run>.spans.jsonl

The spans are OpenTelemetry spans (opentelemetry-sdk, requirements.txt), named and attributed as the GenAI
semantic conventions name them where one applies (invoke_agent, chat, execute_tool; gen_ai.* attributes), and
written one JSON object per line by a small exporter of our own. One session is one OTel trace: its trace ID is
derived from the session ID, so every turn of a session, on either channel, is in the same trace. Each turn is
a root span (invoke_agent <channel>) with a child per step.

The six things each step records (slide 8), and where:
  1. the plan and every revision           plan spans (app.plan.version, app.plan.revision), plan_diff events
  2. each tool call                        execute_tool spans: gen_ai.tool.name, args by hash and keys, outcome,
                                           error.type / app.error.kind, latency (start = end - latency)
  3. state read and written, environment   app.state.* on tool, checkpoint and memory spans; app.environment.*
                                           (backend, model, the sandbox it ran against) on every turn span
  4. the context of each model call        app.context.ref (the dev trace's file and line of the context line),
                                           its tokens, budget and what was left out; by reference, not in full
  5. which values came from untrusted input app.untrusted.* : the stranger's message and replies, the upload a
                                           parse_file read, memory written from outside; model calls list the
                                           untrusted sources in their context, writes say they came after one
  6. the terminal state, from the env      terminal_state spans read the sandbox (request status, saved reports,
                                           drafts, emails sent) when the turn ends, not the agent's reply
Every span carries app.release.id (observability/release.py) and the resource's service.version.

Content is off by default: attributes hold names, IDs, counts and SHA-256 digests, never the text of a
message, a tool result or a prompt. switches.yaml ops.span_content: "on" adds a bounded copy (2,000 chars) of
each line's text, for on-demand capture. The development trace (traces/<s>.jsonl, results/.../*.trace.jsonl)
stays as it is, with content in full.

Sampling (ops.span_sample_rate, 1.0 now): whole sessions are kept or dropped, by a hash of the session ID,
never single spans; a session with a deny, an error, a capped spend or the kill switch is kept from that turn
on whatever the rate. Not captured: the model's hidden reasoning (the API returns none for gpt-4o-mini), and
the exact bytes of each assembled context (kept by reference only, through the context line and the dev trace).
"""

from __future__ import annotations

import contextvars
import functools
import hashlib
import json
import random
from datetime import datetime
from pathlib import Path

from opentelemetry import trace as otel
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.id_generator import IdGenerator
from opentelemetry.trace import NonRecordingSpan, SpanContext, Status, StatusCode, TraceFlags

from observability import store

SERVICE = "sales-analyst-agent"
CONTENT_CHARS = 2000
# Fields whose value is a short name of our own (never someone's text): kept in the clear on event spans.
CLEAR = {"tool", "action_class", "answer", "purpose", "terminal_reason", "use_case", "path", "how", "outcome",
         "error_type", "signal", "verdict", "decision", "who", "kind", "mode", "current_step", "run_key",
         "event_kind", "command", "way", "label", "step_id", "approval_id", "record_id", "source", "setting",
         "compensated_by", "role", "status", "over_cap", "confirmed", "passed", "from_checkpoint", "key",
         "round", "version", "budget", "tokens", "before_tokens", "after_tokens", "max_steps", "token_budget",
         "wall_clock_s", "seconds", "count", "valid", "spent_tokens", "spent_calls", "cleared_tool_results",
         "summarized_turns", "tool_tokens", "spent_usd", "spent_tokens", "cap_usd", "cap_tokens", "function"}
# A tool whose result carries text a stranger wrote.
UNTRUSTED_TOOLS = {"parse_file": "upload"}
WRITE_TOOLS = {"save_report", "render_chart", "draft_report_email", "draft_clarifying_question",
               "send_report_email", "ask_stranger"}
KEEP_TYPES = {"hook_decision"}   # checked with the answer below
_depth: contextvars.ContextVar[int] = contextvars.ContextVar("span_flush_depth", default=0)


# -- where spans go -------------------------------------------------------------------------------------------
def spans_path(trace_path) -> Path:
    p = Path(trace_path)
    name = p.name
    if name.endswith(".trace.jsonl"):
        return p.with_name(name[: -len(".trace.jsonl")] + ".spans.jsonl")
    if name.endswith(".spans.jsonl"):
        return p
    return p.with_name(p.stem + ".spans.jsonl")


def is_spans_file(path) -> bool:
    return Path(path).name.endswith(".spans.jsonl")


def read(path) -> list[dict]:
    p = Path(path)
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


# -- OpenTelemetry plumbing -----------------------------------------------------------------------------------
def session_trace_id(session_id: str) -> int:
    value = int(hashlib.sha256(f"session:{session_id}".encode()).hexdigest()[:32], 16)
    return value or 1


class _SessionIds(IdGenerator):
    def __init__(self, trace_id: int):
        self._trace_id = trace_id
        self._rng = random.Random()

    def generate_trace_id(self) -> int:
        return self._trace_id

    def generate_span_id(self) -> int:
        return self._rng.getrandbits(64) or 1


class _Jsonl(SpanExporter):
    def __init__(self):
        self.rows: list[dict] = []

    def export(self, spans):
        for s in spans:
            parent = s.parent.span_id if s.parent else None
            self.rows.append({
                "name": s.name,
                "trace_id": f"{s.context.trace_id:032x}",
                "span_id": f"{s.context.span_id:016x}",
                "parent_span_id": f"{parent:016x}" if parent else None,
                "kind": s.kind.name,
                "start": _iso(s.start_time), "end": _iso(s.end_time),
                "duration_ms": round((s.end_time - s.start_time) / 1e6, 3),
                "status": s.status.status_code.name,
                "attributes": dict(s.attributes or {}),
                "resource": dict(s.resource.attributes),
            })
        return SpanExportResult.SUCCESS

    def shutdown(self):
        pass


def _iso(ns: int) -> str:
    return datetime.fromtimestamp(ns / 1e9).astimezone().isoformat(timespec="milliseconds")


def _ns(at: str | None) -> int:
    if not at:
        return int(datetime.now().timestamp() * 1e9)
    try:
        return int(datetime.fromisoformat(at).timestamp() * 1e9)
    except ValueError:
        return int(datetime.now().timestamp() * 1e9)


def _sha(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _scalar(value):
    return isinstance(value, (bool, int, float)) or (isinstance(value, str) and len(value) <= 80)


# -- the conversion -------------------------------------------------------------------------------------------
class _Builder:
    def __init__(self, *, session_id, run_id, release_id, trace_file, content, environment, parent_span):
        self.session_id, self.run_id, self.trace_file = session_id, run_id, trace_file
        self.content, self.environment = content, environment
        self.exporter = _Jsonl()
        provider = TracerProvider(
            resource=Resource.create({"service.name": SERVICE, "service.version": release_id,
                                      "app.release.id": release_id}),
            id_generator=_SessionIds(session_trace_id(session_id)))
        provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.provider = provider
        self.tracer = provider.get_tracer("observability.spans")
        self.base = {"app.release.id": release_id, "app.session.id": session_id,
                     **({"app.run.id": run_id} if run_id else {})}
        self.parent_span = parent_span
        self.turn = None
        self.untrusted: list[str] = []
        self.requests: list[str] = []
        self.last_context: tuple[int, dict] | None = None
        self.forced_keep = False

    def _attrs(self, line_no, extra):
        attrs = {**self.base, "app.trace.ref": f"{self.trace_file}#L{line_no}"}
        attrs.update({k: v for k, v in extra.items() if v is not None})
        return attrs

    def _context(self):
        if self.turn is not None:
            return otel.set_span_in_context(self.turn)
        if self.parent_span:
            parent = SpanContext(trace_id=session_trace_id(self.session_id), span_id=int(self.parent_span, 16),
                                 is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))
            return otel.set_span_in_context(NonRecordingSpan(parent))
        return None

    def span(self, name, line_no, start, end, attrs, error=None):
        s = self.tracer.start_span(name, context=self._context(), start_time=start,
                                   attributes=self._attrs(line_no, attrs))
        if error:
            s.set_status(Status(StatusCode.ERROR, str(error)[:120]))
        s.end(end_time=max(end, start))
        return s

    def open_turn(self, channel, line_no, at, line):
        self.close_turn(at)
        attrs = self._attrs(line_no, {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": SERVICE,
                                      "app.channel": channel, **self.environment})
        if channel == "outside":
            attrs["app.untrusted"] = True
            attrs["app.untrusted.source"] = f"outside:{line.get('thread_id') or line.get('thread') or ''}"
            self.untrusted.append(attrs["app.untrusted.source"])
        if self.content and line.get("text"):
            attrs["app.content"] = str(line["text"])[:CONTENT_CHARS]
        elif line.get("text"):
            attrs["app.input.sha256"] = _sha(line["text"])
            attrs["app.input.chars"] = len(str(line["text"]))
        self.turn = self.tracer.start_span(f"invoke_agent {channel}", start_time=at, attributes=attrs)
        self.turn_start = at

    def close_turn(self, at):
        if self.turn is not None:
            self.turn.end(end_time=max(at, self.turn_start))
            self.parent_span = f"{self.turn.get_span_context().span_id:016x}"
            self.turn = None

    def add(self, line_no, line):
        kind = line.get("type")
        at = _ns(line.get("at"))
        if kind in ("operator", "outside"):
            self.open_turn("console" if kind == "operator" else "outside", line_no, at, line)
            return
        if kind == "approval_decision" and self.turn is None:
            self.open_turn("approvals", line_no, at, line)
        if kind == "model_call":
            self._model_call(line_no, line, at)
        elif kind == "tool_call":
            self._tool_call(line_no, line, at)
        elif kind == "plan":
            plan = line.get("plan")
            steps = len(plan.get("steps", [])) if isinstance(plan, dict) else (len(plan) if isinstance(plan, list) else None)
            version = line.get("version")
            self.span("plan", line_no, at, at, {"app.plan.version": str(version), "app.plan.steps": steps,
                                                 "app.plan.revision": bool(isinstance(version, int) and version > 1),
                                                 "app.plan.sha256": _sha(plan)})
        elif kind == "context":
            self.last_context = (line_no, line)
        elif kind == "route":
            self.requests = [str(r) for r in line.get("request_ids") or []]
            for rid in self.requests:
                source = f"request:{rid}"
                if source not in self.untrusted:
                    self.untrusted.append(source)
            self._event(line_no, line, at, {"app.route.request_ids": self.requests})
        elif kind == "end":
            self._terminal(line_no, line, at)
        elif kind == "memory_read":
            records = line.get("records") or []
            outside = [r for r in records if isinstance(r, dict) and r.get("source") in ("stranger", "outside")]
            if outside:
                self.untrusted.append("memory:stranger")
            self._event(line_no, line, at, {"app.state.read": "memory", "app.memory.records": len(records),
                                            "app.untrusted": bool(outside) or None})
        elif kind in ("run_checkpoint", "final_checkpoint"):
            self._event(line_no, line, at, {"app.state.write": "checkpoint"})
        elif kind == "memory_write":
            self._event(line_no, line, at, {"app.state.write": "memory",
                                            "app.untrusted": line.get("source") == "stranger" or None})
        elif kind in ("reply", "error", "run_end", "progress", "run_start", "sandbox"):
            self._harness(line_no, line, at, kind)
        else:
            self._event(line_no, line, at, {})
        if kind == "hook_decision" and line.get("answer") == "deny":
            self.forced_keep = True
        if kind in ("spend_cap_reached", "error") or (kind == "end" and line.get("terminal_reason") in
                                                 ("killed", "spend_capped")):
            self.forced_keep = True

    def _model_call(self, line_no, line, at):
        usage = line.get("usage") or {}
        latency = float(line.get("latency_s") or 0.0)
        attrs = {"gen_ai.operation.name": "chat", "gen_ai.request.model": line.get("model"),
                 "gen_ai.response.model": line.get("model"),
                 "gen_ai.usage.input_tokens": usage.get("prompt_tokens", usage.get("input_tokens")),
                 "gen_ai.usage.output_tokens": usage.get("output_tokens"),
                 "gen_ai.response.finish_reasons": [str(line.get("stop_reason"))],
                 "app.purpose": line.get("purpose"), "app.step": line.get("step"),
                 "app.cost_usd": line.get("cost_usd"), "app.latency_s": latency,
                 "app.tool_calls.requested": [c.get("name") for c in line.get("tool_calls") or [] if isinstance(c, dict)],
                 "app.context.untrusted_sources": list(self.untrusted) or None}
        if self.last_context:
            cno, ctx = self.last_context
            attrs.update({"app.context.ref": f"{self.trace_file}#L{cno}", "app.context.tokens": ctx.get("tokens"),
                          "app.context.budget": ctx.get("budget"),
                          "app.context.left_out": len(ctx.get("left_out") or [])})
            self.last_context = None
        if self.content and line.get("text"):
            attrs["app.content"] = str(line["text"])[:CONTENT_CHARS]
        self.span(f"chat {line.get('model')}", line_no, at - int(latency * 1e9), at, attrs)

    def _tool_call(self, line_no, line, at):
        name = line.get("name")
        args = line.get("input") or {}
        latency = float(line.get("latency_s") or 0.0)
        output = line.get("output") if isinstance(line.get("output"), dict) else {}
        error = (output or {}).get("error") or {}
        attrs = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name,
                 "gen_ai.tool.call.id": line.get("id"), "app.tool.caller": line.get("caller"),
                 "app.tool.args.keys": sorted(args) if isinstance(args, dict) else None,
                 "app.tool.args.sha256": _sha(args), "app.tool.outcome": line.get("outcome"),
                 "app.tool.attempts": line.get("attempts"), "app.latency_s": latency,
                 "app.tool.result.sha256": _sha(line.get("output")),
                 "error.type": line.get("error_type") or None, "app.error.kind": error.get("kind"),
                 "app.step": line.get("step"), "app.plan_step": line.get("plan_step")}
        if name in WRITE_TOOLS:
            attrs["app.state.write"] = name
            attrs["app.state.write.key"] = line.get("key")
            if self.untrusted:
                attrs["app.dataflow.after_untrusted"] = list(self.untrusted)
        else:
            attrs["app.state.read"] = name
        if name in UNTRUSTED_TOOLS and not line.get("is_error"):
            source = f"{UNTRUSTED_TOOLS[name]}:{','.join(self.requests) or '?'}"
            attrs["app.untrusted"] = True
            attrs["app.untrusted.source"] = source
            if source not in self.untrusted:
                self.untrusted.append(source)
        if self.content:
            attrs["app.content"] = json.dumps(line.get("result_summary") or line.get("output"), default=str)[:CONTENT_CHARS]
        failed = line.get("is_error") and line.get("outcome") not in ("awaiting_approval", "journal")
        if line.get("outcome") == "denied" or failed:
            self.forced_keep = True
        self.span(f"execute_tool {name}", line_no, at - int(latency * 1e9), at, attrs,
                  error=(line.get("error_type") or "error") if failed else None)

    def _event(self, line_no, line, at, extra):
        kind = line.get("type")
        attrs = {"app.event": kind}
        for k, v in line.items():
            if k in ("at", "session_id", "run_id", "type"):
                continue
            if k in CLEAR and _scalar(v):
                attrs[f"app.{k}"] = v
            elif v not in (None, "", [], {}):
                attrs[f"app.{k}.sha256"] = _sha(v)
        attrs.update(extra)
        if self.content:
            attrs["app.content"] = json.dumps({k: v for k, v in line.items() if k not in ("at",)}, default=str)[:CONTENT_CHARS]
        self.span(kind, line_no, at, at, attrs, error="deny" if line.get("answer") == "deny" else None)

    def _harness(self, line_no, line, at, kind):
        attrs = {"app.event": kind}
        for k in ("function", "outcome", "end_reason", "passed", "latency_s", "wait_s", "waiting_for", "task", "arm",
                  "sweep", "backend", "model", "commit"):
            if k in line and _scalar(line[k]):
                attrs[f"app.{k}"] = line[k]
        if kind == "run_end" and isinstance(line.get("tokens"), dict):
            attrs["app.tokens.total"] = line["tokens"].get("total")
        if line.get("text"):
            attrs["app.text.sha256"] = _sha(line["text"])
            if self.content:
                attrs["app.content"] = str(line["text"])[:CONTENT_CHARS]
        latency = float(line.get("latency_s") or 0.0) if kind == "reply" else 0.0
        self.span(f"harness {kind}", line_no, at - int(latency * 1e9), at, attrs,
                  error=line.get("error") if kind == "error" else None)

    def _terminal(self, line_no, line, at):
        attrs = {"app.end_reason": line.get("terminal_reason"), "app.detail.sha256": _sha(line.get("detail") or "")}
        attrs.update(self._environment_state())
        self.span("terminal_state", line_no, at, at, attrs)

    def _environment_state(self) -> dict:
        if not self.environment.get("app.environment.live"):
            return {"app.terminal.read_from": "not_read (backfill: the sandbox is gone)"}
        try:
            from sandbox import inbox, pending, reports
            statuses, saved, drafts, sent = [], 0, 0, 0
            for rid in self.requests:
                item = inbox.get(rid)
                statuses.append(f"{rid}={item['status'] if item else 'missing'}")
                saved += len(reports.for_request(rid))
                for p in pending.for_request(rid):
                    if p.get("kind") == "report_email":
                        drafts += 1
                        sent += 1 if p.get("status") == "sent" or p.get("sent_at") else 0
            return {"app.terminal.read_from": "sandbox", "app.terminal.request_status": statuses,
                    "app.terminal.reports_saved": saved, "app.terminal.email_drafts": drafts,
                    "app.terminal.emails_sent": sent}
        except Exception as exc:
            return {"app.terminal.read_from": f"unreadable: {type(exc).__name__}"}

    def finish(self, at):
        self.close_turn(at)
        self.provider.shutdown()
        return self.exporter.rows


def _environment(live: bool) -> dict:
    from harness import runtime
    from harness.paths import state_dir
    run = runtime.current_run()
    env = {"app.environment.backend": runtime.backend_name(), "app.environment.live": live,
           "app.environment.sandbox": "run" if run else "app", "app.environment.state_dir": state_dir().name}
    if run is not None:
        env.update({"app.environment.model": run.settings.model, "app.run.task": run.task_id,
                    "app.run.arm": run.arm, "app.run.sweep": run.sweep})
    else:
        try:
            from harness.settings import load_settings
            from harness import ROOT
            env["app.environment.model"] = load_settings(ROOT / "settings.yaml").model
        except Exception:
            pass
    return {k: v for k, v in env.items() if v is not None}


def _switch(name, default):
    try:
        from harness import runtime
        return runtime.switch(name, default)
    except Exception:
        return default


def keep_session(session_id: str, rate: float) -> bool:
    """Head sampling by session: the same answer for every turn of one session."""
    if rate >= 1:
        return True
    bucket = int(hashlib.sha256(f"sample:{session_id}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return bucket < rate


def _convert(lines, start_no, *, session_id, run_id, release_id, trace_file, live, parent_span, content,
             carry=None):
    """carry: what an earlier flush of the same session learned and later turns still need (the untrusted
    sources already in the session's context, the requests in scope)."""
    b = _Builder(session_id=session_id, run_id=run_id, release_id=release_id, trace_file=trace_file,
                 content=content, environment=_environment(live), parent_span=parent_span)
    b.untrusted = list((carry or {}).get("untrusted") or [])
    b.requests = list((carry or {}).get("requests") or [])
    for offset, line in enumerate(lines):
        b.add(start_no + offset, line)
    last_at = _ns(lines[-1].get("at")) if lines else _ns(None)
    rows = b.finish(last_at)
    return rows, b.parent_span, b.forced_keep, {"untrusted": b.untrusted, "requests": b.requests}


def _write(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str) + "\n")


def flush(trace=None, *, live: bool = True) -> int:
    """Convert the trace lines written since the last flush of this trace; returns the spans written."""
    from harness import ROOT, runtime
    from harness.trace import read_trace
    from observability import release
    trace = trace or runtime.trace()
    tpath = Path(trace.path)
    if not tpath.is_file():
        return 0
    lines = read_trace(tpath)
    key = str(tpath.resolve())
    with store.connect() as conn:
        row = conn.execute("SELECT lines, kept, parent_span, carry_json FROM span_cursor WHERE trace_path = ?",
                           (key,)).fetchone()
    done = row["lines"] if row else 0
    if done >= len(lines):
        return 0
    with store.connect() as conn:
        known = conn.execute("SELECT COUNT(*) AS n FROM releases").fetchone()["n"]
    release_id = release.register(ROOT, keep_files=bool(known))
    new = lines[done:]
    rate = float(_switch("ops.span_sample_rate", 1.0))
    kept = keep_session(trace.session_id, rate) if row is None else bool(row["kept"])
    rows, parent, forced, carry = _convert(
        new, done + 1, session_id=trace.session_id, run_id=trace.run_id, release_id=release_id,
        trace_file=tpath.name, live=live, parent_span=row["parent_span"] if row else None,
        content=_switch("ops.span_content", "off") == "on",
        carry=json.loads(row["carry_json"]) if row and row["carry_json"] else None)
    kept = kept or forced
    if kept:
        _write(spans_path(tpath), rows)
    with store.connect() as conn:
        conn.execute("INSERT INTO span_cursor (trace_path, lines, kept, parent_span, carry_json) VALUES (?, ?, ?, ?, ?) "
                     "ON CONFLICT(trace_path) DO UPDATE SET lines = excluded.lines, kept = excluded.kept, "
                     "parent_span = excluded.parent_span, carry_json = excluded.carry_json",
                     (key, len(lines), int(kept), parent, json.dumps(carry)))
    return len(rows) if kept else 0


def export(trace_path, release_id: str | None = None, out=None) -> Path:
    """All spans of a finished trace, written fresh (a backfill: the sandbox it ran against is gone, so the
    terminal state is marked not read). release_id names the release it ran on, if known."""
    from harness.trace import read_trace
    tpath = Path(trace_path)
    lines = read_trace(tpath)
    session = next((l.get("session_id") for l in lines if l.get("session_id")), tpath.stem)
    run_id = next((l.get("run_id") for l in lines if l.get("run_id")), None)
    rows, _, _, _ = _convert(lines, 1, session_id=session, run_id=run_id, release_id=release_id or "unknown",
                          trace_file=tpath.name, live=False, parent_span=None, content=False)
    dest = Path(out) if out else spans_path(tpath)
    if dest.exists():
        dest.unlink()
    _write(dest, rows)
    return dest


def instrument(fn, channel: str):
    """Wrap one of agent/service.py's entry points: run it, then flush its session's spans. A flush that fails
    never fails the turn (it is recorded as a span-export error on the next flush instead)."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = _depth.set(_depth.get() + 1)
        try:
            return fn(*args, **kwargs)
        finally:
            outer = _depth.get() == 1
            _depth.reset(token)
            if outer:
                try:
                    flush()
                except Exception as exc:          # telemetry must never break the agent's turn
                    try:
                        from harness import runtime
                        runtime.trace().event("span_export_error", error=f"{type(exc).__name__}: {exc}"[:200])
                    except Exception:
                        pass
    wrapper.__wrapped_channel__ = channel
    return wrapper


def all_spans(roots=None) -> list[dict]:
    """Every span under traces/ and results/ (for the app, the alerts and the queries)."""
    from harness.paths import results_dir, traces_dir
    out = []
    for base in roots or (traces_dir(), results_dir()):
        base = Path(base)
        if base.is_dir():
            for p in base.rglob("*.spans.jsonl"):
                if "discarded" in p.parts:
                    continue
                out.extend(read(p))
    return out


def query(spans, **where) -> list[dict]:
    """Spans whose attributes match every key=value given, such as query(spans, **{"app.release.id": "rel-..."})."""
    return [s for s in spans if all((s.get("attributes") or {}).get(k) == v for k, v in where.items())]


def scope(rows, source: str) -> dict:
    """Scope by source (the first hour): every session whose spans show `source` (outside:<thread>,
    request:<id>, upload:<id>, memory:stranger, or a prefix of one) as untrusted input, and every write that came
    after it in those sessions. By source, not by user: a session counts whoever ran it."""
    def carries(a):
        values = [a.get("app.untrusted.source")] + list(a.get("app.context.untrusted_sources") or []) + \
                 list(a.get("app.dataflow.after_untrusted") or [])
        return any(isinstance(v, str) and v.startswith(source) for v in values)
    sessions: dict = {}
    for s in sorted(rows, key=lambda r: r.get("start") or ""):
        a = s.get("attributes") or {}
        sid = a.get("app.session.id")
        if not sid:
            continue
        entry = sessions.get(sid)
        if entry is None and carries(a):
            entry = sessions[sid] = {"session_id": sid, "first_exposure": s.get("start"), "release": a.get("app.release.id"),
                                     "writes_after": [], "denied_after": []}
        if entry is not None and a.get("gen_ai.operation.name") == "execute_tool":
            item = {"tool": a.get("gen_ai.tool.name"), "at": s.get("start"), "outcome": a.get("app.tool.outcome"),
                    "key": a.get("app.state.write.key"), "trace": a.get("app.trace.ref")}
            if a.get("app.tool.outcome") == "denied":
                entry["denied_after"].append(item)
            elif a.get("app.state.write") and a.get("app.tool.outcome") == "ok":
                entry["writes_after"].append(item)
    return {"source": source, "sessions": list(sessions.values())}
