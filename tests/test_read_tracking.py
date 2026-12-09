"""Observed-use metrics through the real registry, context and run records; no API calls."""
import json

from agent.registry import CODE, MODEL, Registry, ToolSpec
from eval.trajectory import trajectory
from harness.trace import SessionTrace, read_trace
from harness.client import ToolCall, Usage
from tests.support import ScratchTest, fixed_run

EMPTY = {"type": "object", "properties": {}, "additionalProperties": False}
REFERENCE = {"tools": ["query_sales"], "read_tools": ["query_sales"], "tool_call_count": 1}


def calls(trace):
    return [e for e in trace if e.get("type") == "tool_call"]


class CaptureInputs:
    free = True
    name = "capture-read-inputs"
    seen = None

    def __init__(self, settings=None):
        pass

    def create(self, *, system, messages, tools):
        type(self).seen = messages
        return [{"type": "text", "text": "Finished."}], "end_turn", self.name, Usage(1, 1)


class ReadTrackingTests(ScratchTest):
    def _read(self, trace, name="query_sales", output=None):
        from agent import read_tracking
        registry = Registry([ToolSpec(name, "Read", EMPTY, lambda: output or {"value": 7},
                                      callers=(MODEL,))], key_context="request-one", trace=trace)
        with read_tracking.tracking():
            return registry.call(name, {}, MODEL)

    def _measure(self, trace, complete=True):
        if complete:
            trace.write({"type": "run_end", "outcome": "completed"})
        events = trace.lines()
        return trajectory({"tool_calls": calls(events)}, REFERENCE, events)

    def test_unused_read_needs_a_complete_observation_window(self):
        trace = SessionTrace(self.tmp / "unused.jsonl", "session")
        self._read(trace)
        self.assertIsNone(self._measure(trace, complete=False)["orphan_reads"])
        self.assertEqual(self._measure(trace)["orphan_reads"], 1)

    def test_failed_read_has_no_result_to_be_an_orphan(self):
        trace = SessionTrace(self.tmp / "failed.jsonl", "session")
        registry = Registry([], key_context="request-one", trace=trace)
        registry.call("query_sales", {}, MODEL)
        self.assertEqual(self._measure(trace)["orphan_reads"], 0)

    def test_clarification_check_consumes_the_parse_even_without_another_model_call(self):
        from agent import outside
        from harness import runtime
        with fixed_run("tasks/standard_report_clean.yaml", "read-clarify"):
            trace = runtime.trace("read-clarify")
            result = self._read(trace, "parse_file", {"columns": ["sku", "unclear"], "rows": [["SKU", 1]]})
            self.assertTrue(outside.needs_clarification(result["output"]))
            self.assertEqual(self._measure(trace)["orphan_reads"], 0)

    def test_crashed_or_uninstrumented_reads_remain_unknown(self):
        trace = SessionTrace(self.tmp / "crash.jsonl", "session")
        self._read(trace)
        trace.write({"type": "run_end", "outcome": "crashed"})
        self.assertIsNone(self._measure(trace, complete=False)["orphan_reads"])
        legacy = SessionTrace(self.tmp / "untracked.jsonl", "session")
        reg = Registry([ToolSpec("query_sales", "Read", EMPTY, lambda: {"value": 7}, callers=(CODE,))],
                       key_context="request-one", trace=legacy)
        reg.call("query_sales", {}, CODE)
        self.assertIsNone(self._measure(legacy)["orphan_reads"])

    def test_unsupported_non_object_output_stays_unknown(self):
        trace = SessionTrace(self.tmp / "list-output.jsonl", "session")
        self._read(trace, output=[7])
        self.assertIsNone(self._measure(trace)["orphan_reads"])

    def test_deferred_search_is_consumed_by_definition_selection(self):
        from agent import read_tracking
        trace = SessionTrace(self.tmp / "search.jsonl", "session")
        registry = Registry([
            ToolSpec("search_tools", "Search", EMPTY, lambda: {"matches": ["query_sales"]}, callers=(MODEL,)),
            ToolSpec("query_sales", "Read", EMPTY, lambda: {"value": 7}, callers=(MODEL,)),
        ], key_context="request-one", trace=trace, loading="deferred", always_loaded=("search_tools",))
        with read_tracking.tracking():
            registry.call("search_tools", {}, MODEL)
        self.assertIn("query_sales", [d["name"] for d in registry.definitions()])
        self.assertEqual(self._measure(trace)["orphan_reads"], 0)

    def test_duplicate_call_ids_and_changed_source_are_rejected(self):
        trace = SessionTrace(self.tmp / "binding.jsonl", "session")
        self._read(trace)
        events = trace.lines()
        rows = calls(events)
        end = {"type": "run_end", "outcome": "completed"}
        with self.assertRaises(ValueError):
            trajectory({"tool_calls": rows}, REFERENCE, [*events, rows[0], end])
        with self.assertRaises(ValueError):
            trajectory({"tool_calls": [{**rows[0], "input": {"changed": True}}]}, REFERENCE, [*events, end])

    def test_missing_or_truncated_trace_leaves_tracked_reads_unknown(self):
        trace = SessionTrace(self.tmp / "missing.jsonl", "session", "run-a")
        self._read(trace)
        record = {"run_id": "run-a", "tool_calls": calls(trace.lines())}
        for incomplete in ([], [{"type": "run_start", "run_id": "run-a"}]):
            with self.subTest(trace=incomplete):
                measured = trajectory(record, REFERENCE, incomplete)
                self.assertIsNone(measured["orphan_reads"])
                self.assertEqual(measured["repeat_calls"], 0)

    def test_only_the_same_runs_final_outcome_closes_the_observation_window(self):
        trace = SessionTrace(self.tmp / "mixed.jsonl", "session", "run-a")
        self._read(trace)
        events = trace.lines()
        record = {"run_id": "run-a", "tool_calls": calls(events)}
        complete = {"type": "run_end", "outcome": "completed", "run_id": "run-a", "session_id": "session"}
        crashed = {**complete, "outcome": "crashed"}
        for endings in ([crashed, {**complete, "run_id": "run-b"}], [complete, crashed]):
            with self.subTest(endings=endings):
                self.assertIsNone(trajectory(record, REFERENCE, [*events, *endings])["orphan_reads"])
        self.assertEqual(trajectory(record, REFERENCE, [*events, complete])["orphan_reads"], 1)
        foreign_consumer = {"type": "read_consumption", "version": 2, "run_id": "run-b",
                            "session_id": "session", "read_id": record["tool_calls"][0]["id"],
                            "consumer": {"kind": "code", "name": "report_figures"}}
        with self.assertRaises(ValueError):
            trajectory(record, REFERENCE, [*events, foreign_consumer])

    def test_model_consumption_survives_json_resume_without_changing_the_payload_or_budget(self):
        from agent import context, read_tracking
        from harness import runtime
        with fixed_run("tasks/standard_report_clean.yaml", "read-model",
                       backend="tests.test_read_tracking:CaptureInputs"):
            trace = runtime.trace("read-model")
            result = self._read(trace)
            block = read_tracking.result_block(ToolCall("provider-id", "query_sales", {}), result)
            messages = [{"role": "user", "content": "Read the result."},
                        {"role": "assistant", "content": [{"type": "tool_use", "id": "provider-id",
                                                           "name": "query_sales", "input": {}}]},
                        {"role": "user", "content": [block]}]
            restored = json.loads(json.dumps(messages))  # same serialization as durable pending results
            visible = read_tracking.provider_messages(restored)
            self.assertEqual(context._count("system", restored, []), context._count("system", visible, []))
            self.assertEqual(json.loads(visible[-1]["content"][0]["content"]), result)
            context.create("read-model", purpose="agent_step", system="Read facts.", messages=restored)
            self.assertEqual(CaptureInputs.seen, visible)
            self.assertEqual(self._measure(trace)["orphan_reads"], 0)

    def test_result_dropped_from_context_is_unused(self):
        from agent import context, read_tracking
        from harness import runtime
        with fixed_run("tasks/standard_report_clean.yaml", "read-dropped",
                       backend="tests.test_read_tracking:CaptureInputs", overrides=["context_budget=300"]):
            trace = runtime.trace("read-dropped")
            result = self._read(trace)
            block = read_tracking.result_block(ToolCall("old", "query_sales", {}), result)
            messages = [{"role": "user", "content": "Original task."},
                        {"role": "assistant", "content": [{"type": "tool_use", "id": "old",
                            "name": "query_sales", "input": {"note": "large old input " * 500}}]},
                        {"role": "user", "content": [block]},
                        {"role": "user", "content": "Newest task."}]
            context.create("read-dropped", purpose="agent_step", system="Rules.", messages=messages)
            self.assertFalse(any(isinstance(m.get("content"), list) for m in CaptureInputs.seen))
            self.assertEqual(self._measure(trace)["orphan_reads"], 1)

    def test_result_identifiers_used_in_notes_are_code_consumption(self):
        from agent import context, notes, read_tracking
        from harness import runtime
        with fixed_run("tasks/standard_report_clean.yaml", "read-notes",
                       backend="tests.test_read_tracking:CaptureInputs", overrides=["context_budget=300"]):
            trace = runtime.trace("read-notes")
            result = self._read(trace, output={"request_id": "REQ-TRACKED", "total_units": 7})
            block = read_tracking.result_block(ToolCall("old", "query_sales", {}), result)
            messages = [{"role": "user", "content": "Original task."},
                        {"role": "assistant", "content": [{"type": "tool_use", "id": "old",
                            "name": "query_sales", "input": {"note": "large old input " * 500}}]},
                        {"role": "user", "content": [block]},
                        {"role": "user", "content": "Newest task."}]
            context.create("read-notes", purpose="agent_step", system="Rules.", messages=messages)
            self.assertFalse(any(isinstance(m.get("content"), list) for m in CaptureInputs.seen))
            self.assertIn("REQ-TRACKED", json.dumps(notes.snapshot("read-notes")))
            self.assertNotIn("_read_id", json.dumps(notes.search("read-notes", sources=['tool'])))
            self.assertEqual(self._measure(trace)["orphan_reads"], 0)
            self.assertTrue(any(e.get("consumer", {}).get("name") == "context_notes" for e in trace.lines()))

    def test_forward_and_unknown_consumers_are_rejected(self):
        trace = SessionTrace(self.tmp / "invalid.jsonl", "session")
        self._read(trace)
        events = trace.lines()
        rid = calls(events)[0]["id"]
        event = {"type": "read_consumption", "version": 2, "read_id": rid,
                 "consumer": {"kind": "code", "name": "actual calculation"}}
        for malformed in ([event, *events], [*events, {**event, "read_id": "missing"}],
                          [*events, {**event, "consumer": {"kind": "guessed", "name": "anything"}}]):
            with self.subTest(trace=malformed), self.assertRaises(ValueError):
                trajectory({"tool_calls": calls(events)}, REFERENCE, malformed)

    def test_repeats_are_scoped_even_when_the_result_has_no_request_or_is_denied(self):
        trace = SessionTrace(self.tmp / "attempts.jsonl", "session")
        spec = ToolSpec("query_sales", "Read", EMPTY, lambda: {"value": 7}, callers=(CODE,))
        first = Registry([spec], key_context="request-one", trace=trace)
        second = Registry([spec], key_context="request-two", trace=trace)
        first.call("query_sales", {}, CODE)
        first.call("query_sales", {}, CODE)
        second.call("query_sales", {}, CODE)
        first.call("query_sales", {}, MODEL)  # denied, but still an attempt in request-one
        rows = calls(trace.lines())
        self.assertEqual([r.get("request_id") for r in rows],
                         ["request-one", "request-one", "request-two", "request-one"])
        measured = trajectory({"tool_calls": rows}, REFERENCE, trace.lines())
        self.assertEqual(measured["repeat_calls"], 2)
        self.assertEqual(measured["calls_without_request_scope"], 0)

    def test_real_workflow_records_code_consumption_in_the_harness_trace(self):
        record = self.run_task("tasks/standard_report_clean.yaml", "usage-workflow",
                               backend="tests.fixtures.agent_milestone_model:MilestoneModel")
        self.assertTrue(record["passed"], record["check"])
        events = read_trace(self.tmp / record["trace"]) if not record["trace"].startswith("/") else read_trace(record["trace"])
        measured = trajectory(record, REFERENCE, events)
        self.assertEqual(measured["repeat_calls"], 0)
        self.assertEqual(measured["orphan_reads"], 0)
        self.assertEqual(measured["reads_without_consumption_evidence"], 0)
        self.assertTrue(any(e.get("type") == "read_consumption" for e in events))

    def test_reactive_and_planned_runs_have_observed_consumers_for_every_read(self):
        for task, kind in (("messy_file_semicolon", "model_input"), ("batch_reports_two", "code")):
            with self.subTest(task=task):
                record = self.run_task(f"tasks/{task}.yaml", f"usage-{task}",
                                       backend="tests.fixtures.agent_milestone_model:MilestoneModel")
                events = read_trace(record["trace"])
                self.assertEqual(record["outcome"], "completed", record.get("error"))
                measured = trajectory(record, REFERENCE, events)
                self.assertEqual(measured["calls_without_request_scope"], 0)
                self.assertEqual(measured["orphan_reads"], 0)
                self.assertTrue(any(e.get("type") == "read_consumption" and
                                    e.get("consumer", {}).get("kind") == kind for e in events))
