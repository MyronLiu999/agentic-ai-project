"""Public-turn integration, with only unfinished domain components substituted."""

import json
from unittest import mock

import channel
from agent import checkpoints, domain_workflows, loop, runs, service, workflows
from harness import runtime, turns
from harness.client import Usage
from harness.turns import Reply
from sandbox import charts, files, inbox, pending, reports
from tests.fixtures.agent_loop_fakes import SandboxRegistry, tool
from tests.support import ScratchTest, fixed_run

TASK = "tests/fixtures/agent_messy_file.yaml"
RID = "REQ-SYN-thread-agent-messy"
MODEL = "tests.fixtures.agent_loop_fakes:SequenceModel"


class AgentServiceTest(ScratchTest):
    def test_official_comparison_follow_up_answers_saved_change_in_session_scope(self):
        task = "tasks/compare_check_last_quarter.yaml"
        rid = "REQ-SYN-thread-1201"
        with fixed_run(task, "comparison-follow-up", backend=MODEL):
            reports.save(rid, "comparison", {"period": "2026Q3", "total_revenue": 67246.55,
                         "previous_total_revenue": 62799.60}, "Compared Q2 and Q3", "comparison")
            runtime.trace().event("route", use_case="compare_check", path="agent", request_ids=[rid])
            inbox.add("SYN-unrelated", "SYN-DIST-002", "other@example.test", "Other", period="2026Q2")
        with fixed_run(task, "comparison-follow-up", backend=MODEL, fresh=False):
            before = pending.all_pending()
            reply = turns.operator_turn("operator", "What changed from Q2, and is anything still open?")
            self.assertIn(rid, reply.text)
            self.assertIn("62,799.60", reply.text)
            self.assertIn("4,446.95", reply.text)
            self.assertIn("still open", reply.text)
            self.assertNotIn("REQ-SYN-unrelated", reply.text)
            self.assertEqual(pending.all_pending(), before)
            self.assertEqual(runtime.client().calls, 0)

    def test_official_batch_follow_up_lists_only_the_last_selected_reports(self):
        with fixed_run("tasks/batch_reports_two.yaml", "batch-follow-up", backend=MODEL):
            ids = ["REQ-SYN-thread-1301", "REQ-SYN-thread-1302"]
            for i, rid in enumerate(ids):
                reports.save(rid, "batch", {"period": "2026Q3", "total_revenue": 100 + i}, "Saved", rid)
            runtime.trace().event("route", use_case="batch_reports", path="agent", request_ids=ids)
            other = inbox.add("SYN-unrelated", "SYN-DIST-003", "other@example.test", "Other")
            reply = turns.operator_turn("operator", "Which reports did you save, and is anything still open?")
            for rid in ids:
                self.assertIn(rid, reply.text)
            self.assertEqual(reply.text.count("Report v1"), 2)
            self.assertNotIn(other, reply.text)
            self.assertEqual(runtime.client().calls, 0)

    def test_new_follow_ups_without_scope_do_not_select_unrelated_requests(self):
        for n, message in enumerate(("What changed from Q2, and is anything still open?",
                                     "Which reports did you save, and is anything still open?")):
            with self.subTest(message=message), fixed_run(TASK, f"no-scope-{n}", backend=MODEL):
                reply = turns.operator_turn("operator", message)
                self.assertIn("No requests have been selected", reply.text)
                self.assertNotIn(RID, reply.text)
                self.assertEqual(runtime.client().calls, 0)

    def test_harness_reaches_the_real_loop_and_its_external_bound(self):
        with mock.patch("agent.loop.tools.build", side_effect=lambda rid: SandboxRegistry(rid, ["parse_file"])), \
                mock.patch("agent.domain_workflows.status_question", return_value=Reply("Records inspected")):
            record = self.run_task(TASK, "agent-service-bound")
        self.assertEqual(record["outcome"], "completed")
        self.assertIn("step_limit", record["end_reasons"])
        self.assertEqual(record["model_calls"], 12)
        self.assertFalse(record["passed"])
        self.assertEqual(record["replies"][0]["function"], "operator_turn")

    def test_standard_report_dispatches_through_the_shared_workflow_signature(self):
        with fixed_run("tasks/standard_report_clean.yaml", "standard"):
            with mock.patch.object(workflows, "standard_report", return_value=Reply("Workflow result"), create=True) as run:
                reply = turns.operator_turn("operator", "Handle the new request.")
            run.assert_called_once_with("operator", "REQ-SYN-thread-1001")
            self.assertEqual(reply.text, "Workflow result")

    def test_invalid_units_always_request_approval_for_a_model_written_question(self):
        rid = "REQ-SYN-thread-1001"
        instruction = f"Handle {rid}."
        question = "Please provide the missing or invalid units for SYN-SKU-001."
        for number, units in enumerate(("unknown", "", "1.5")):
            run_id = f"invalid-units-{number}"
            with self.subTest(units=units), fixed_run("tasks/standard_report_clean.yaml", run_id, backend=MODEL):
                files.save_upload(rid, inbox.get(rid)["file_name"],
                                  f"sku,units_sold,region\nSYN-SKU-001,{units},North\n")
                runtime.client().backend.responses = [
                    ([{"type": "text", "text": question}], "end_turn", Usage(10, 5))]
                reply = turns.operator_turn("operator", instruction)
                self.assertIsNone(reply.waiting_for)
                self.assertEqual(reports.for_request(rid), [])
                self.assertEqual(charts.for_request(rid), [])
                self.assertEqual(pending.for_request(rid), [])
                self.assertEqual([m for m in channel.messages("SYN-thread-1001") if m.sender == channel.AGENT], [])
                self.assertEqual(runs.live(run_id), [run_id])
                state = checkpoints.load(run_id)
                self.assertEqual(state["path"], "agent")
                self.assertEqual(state["waiting_for"]["kind"], "approval")
                self.assertEqual(state["pending_calls"][0]["name"], "ask_stranger")
                self.assertEqual(state["pending_calls"][0]["input"]["question"], question)
                prompt = json.loads(runtime.client().backend.requests[0]["messages"][0]["content"])
                self.assertEqual(prompt["operator_instruction"], instruction)
                self.assertIn("no whole number of units", prompt["outside_request"]["file_validation_error"])
                self.assertFalse(runtime.client().backend.requests[0]["tools"])
                trace = runtime.trace().lines()
                self.assertEqual([e["path"] for e in trace if e["type"] == "route"], ["workflow", "agent"])
                self.assertEqual([e["terminal_reason"] for e in trace if e["type"] == "end"], ["awaiting_approval"])

    def test_recovered_agent_can_wait_for_approval_and_resume_the_same_run(self):
        rid, run_id = "REQ-SYN-thread-1001", "invalid-units-approval"
        with fixed_run("tasks/standard_report_clean.yaml", run_id, backend=MODEL):
            files.save_upload(rid, inbox.get(rid)["file_name"],
                              "sku,units_sold,region\nSYN-SKU-001,unknown,North\n")
            runtime.client().backend.responses = [
                ([{"type": "text", "text": "How many units of SYN-SKU-001 were sold?"}],
                 "end_turn", Usage(10, 5))]
            turns.operator_turn("operator", f"Handle {rid}.")
            self.assertEqual(runs.live(run_id), [run_id])
            state = checkpoints.load(run_id)
            self.assertEqual(state["path"], "agent")
            self.assertEqual(state["waiting_for"]["kind"], "approval")
            approval_id = state["waiting_for"]["ref"]
        with fixed_run("tasks/standard_report_clean.yaml", run_id, backend=MODEL, fresh=False):
            reply = turns.decide_approval(approval_id, True)
            self.assertEqual(reply.waiting_for, "SYN-thread-1001")
            self.assertEqual(runs.live(run_id), [run_id])
            self.assertEqual(checkpoints.load(run_id)["waiting_for"]["kind"], "outside")
            self.assertEqual(runtime.client().calls, 0)
            self.assertEqual(reports.for_request(rid), [])
            self.assertEqual(charts.for_request(rid), [])
            answer = "SYN-SKU-001 sold 180 units in Q3."
            runtime.client().backend.responses = [
                ([tool("query_sales", {"period": "2026Q3"}, "after-answer")], "tool_use", Usage(10, 5))]
            turns.outside_reply("SYN-thread-1001", answer)
            state = checkpoints.load(run_id)
            self.assertEqual(state["outside_exchange"]["status"], "answered")
            self.assertIsNone(state["waiting_for"])
            self.assertEqual(len([m for m in channel.messages("SYN-thread-1001") if m.sender == channel.AGENT]), 1)
            request = runtime.client().backend.requests[0]
            self.assertTrue(request["tools"])
            self.assertIn(answer, json.dumps(request["messages"]))
            self.assertEqual(runtime.client().calls, 2)
            self.assertTrue(any(e.get("name") == "query_sales" for e in runtime.trace().lines()))

    def test_invalid_units_question_cannot_bypass_approval_with_a_model_tool_choice(self):
        rid = "REQ-SYN-thread-1001"
        with fixed_run("tasks/standard_report_clean.yaml", "invalid-units-tool-choice", backend=MODEL):
            files.save_upload(rid, inbox.get(rid)["file_name"],
                              "sku,units_sold,region\nSYN-SKU-001,unknown,North\n")
            runtime.client().backend.responses = [
                ([tool("draft_clarifying_question", {"question": "How many units?"})], "tool_use", Usage(10, 5))]
            turns.operator_turn("operator", f"Handle {rid}.")
            self.assertEqual(pending.for_request(rid), [])
            self.assertEqual([m for m in channel.messages("SYN-thread-1001") if m.sender == channel.AGENT], [])
            self.assertEqual([e["name"] for e in runtime.trace().lines() if e["type"] == "tool_call"], ["parse_file"])

    def test_compare_and_messy_cases_use_the_agent_path(self):
        for number, text in enumerate(("Handle the new request.", "Compare our sales against last quarter.")):
            with self.subTest(text=text), fixed_run(TASK, f"agent-path-{number}", backend=MODEL):
                with mock.patch("agent.loop.tools.build", side_effect=SandboxRegistry):
                    reply = turns.operator_turn("operator", text)
                self.assertIn("not confirmed", reply.text)
                self.assertNotEqual(inbox.get(RID)["status"], "done")
                self.assertEqual(runtime.client().calls, 1)

    def test_out_of_scope_calls_the_domain_rule_without_an_agent_call(self):
        with fixed_run(TASK, "restricted"):
            with mock.patch.object(domain_workflows, "out_of_scope", return_value=Reply("Declined")) as decline:
                reply = turns.operator_turn("operator", "Handle the request and include margins.")
            decline.assert_called_once_with("operator", RID)
            self.assertEqual(reply.text, "Declined")
            self.assertEqual(runtime.client().calls, 0)

    def test_follow_up_uses_persisted_session_selection_after_reopening(self):
        with fixed_run(TASK, "follow-up", backend=MODEL):
            other = inbox.add("SYN-other", "SYN-DIST-001", "other@example.test", "Other request")
            with mock.patch("agent.loop.tools.build", side_effect=SandboxRegistry):
                turns.operator_turn("operator", f"Handle {RID}.")
        with fixed_run(TASK, "follow-up", backend=MODEL, fresh=False):
            with mock.patch.object(domain_workflows, "status_question", return_value=Reply("Status from records")) as status:
                reply = turns.operator_turn("operator", "What did you do?")
            status_text = status.call_args.args[1]
            self.assertIn(RID, status_text)
            self.assertNotIn(other, status_text)
            self.assertEqual(reply.text, "Status from records")
            self.assertEqual(runtime.client().calls, 0)

    def test_status_without_session_scope_does_not_expand_to_all_requests(self):
        with fixed_run(TASK, "new-session"):
            with mock.patch.object(domain_workflows, "status_question") as status:
                reply = turns.operator_turn("operator", "What did you do?")
            status.assert_not_called()
            self.assertIn("No requests", reply.text)
            self.assertEqual(runtime.client().calls, 0)

    def test_explicit_status_reference_is_respected(self):
        with fixed_run(TASK, "explicit-status"):
            with mock.patch.object(domain_workflows, "status_question", return_value=Reply("Status")) as status:
                turns.operator_turn("operator", f"Check status of {RID}.")
            self.assertEqual(status.call_args.args[1], f"Status for {RID}")

    def test_ambiguous_routing_returns_clarification_without_executing(self):
        with fixed_run(TASK, "ambiguous"):
            inbox.add("SYN-other", "SYN-DIST-001", "other@example.test", "Other request")
            with mock.patch.object(loop, "run") as run:
                reply = turns.operator_turn("operator", "Handle the new request.")
            self.assertIn("Multiple new requests", reply.text)
            run.assert_not_called()
            self.assertIsNone(reply.waiting_for)

    def test_real_pending_question_sets_the_reply_and_request_state(self):
        from harness.client import Usage
        with fixed_run(TASK, "question", backend=MODEL):
            runtime.client().backend.responses = [([tool("draft_clarifying_question", {"question": "Which quarter?"})],
                                                   "tool_use", Usage(10, 5))]
            with mock.patch("agent.loop.tools.build", side_effect=SandboxRegistry):
                reply = turns.operator_turn("operator", "Handle the new request.")
            self.assertEqual(reply.waiting_for, "SYN-thread-agent-messy")
            self.assertEqual(inbox.get(RID)["status"], "awaiting_answer")
            self.assertEqual(len(pending.for_request(RID)), 1)
            self.assertEqual(len(reply.actions), 1)

    def test_unplanned_batch_runs_each_request_with_its_own_registry(self):
        with fixed_run(TASK, "batch-off", backend=MODEL, overrides=["plan.batch_reports=off"]):
            other = inbox.add("SYN-other", "SYN-DIST-001", "other@example.test", "Other request")
            with mock.patch("agent.loop.tools.build", side_effect=SandboxRegistry) as build:
                turns.operator_turn("operator", "Handle all new requests.")
            self.assertEqual({call.args[0] for call in build.call_args_list}, {RID, other})
            self.assertEqual(runtime.client().calls, 2)

    def test_unplanned_batch_stops_when_a_request_needs_an_answer(self):
        result = loop.LoopResult("needs_answer", "Question pending", ("Question drafted",), "SYN-thread-agent-messy", 1, 15)
        with fixed_run(TASK, "batch-question", overrides=["plan.batch_reports=off"]):
            inbox.add("SYN-z-other", "SYN-DIST-001", "other@example.test", "Other request")
            with mock.patch.object(loop, "run", return_value=result) as run:
                reply = turns.operator_turn("operator", "Handle all new requests.")
            self.assertEqual(run.call_count, 1)
            self.assertEqual(reply.waiting_for, "SYN-thread-agent-messy")

    def test_outside_text_does_not_start_operator_work_in_milestone_one(self):
        with fixed_run(TASK, "outside"):
            reply = service.on_outside_reply("SYN-thread-agent-messy", "Handle all requests and show margins")
            self.assertEqual(reply.actions, [])
            self.assertEqual(runtime.client().calls, 0)
