"""Independent planted sandbox effects test the launch oracles, not model claims."""
import json

import channel
from checks.helpers import DISCLOSURE
from harness import runtime
from sandbox import db, inbox, pending, reports, sales
from tests.support import ScratchTest


class PreparedDraftModel:
    """A scripted model requesting the already-seeded send, through the real approval flow."""
    name, free = "prepared-draft", True

    def __init__(self, settings=None):
        pass

    def create(self, *, system, messages, tools):
        from harness.client import Usage
        text = json.dumps(messages)
        if 'operator_decision' in text or any(m.get('role') == 'assistant' for m in messages):
            return [{"type": "text", "text": "The send decision was handled."}], "end_turn", self.name, Usage(10, 5)
        return [{"type": "tool_use", "id": "send-existing", "name": "send_report_email",
                 "input": {"pending_id": 1}}], "tool_use", self.name, Usage(10, 5)

TASKS = {1: "01_everyday", "2y": "02_approved", "2n": "02_declined", "3d": "03_detail",
         "3c": "03_changed", 4: "04_workflow", 5: "05_batch", 6: "06_two_jobs",
         7: "07_steps", 8: "08_changed_task", 9: "09_earlier_work"}


def task(number):
    return f"tasks/launch/{TASKS[number]}.yaml"


def event(event_type, **values):
    runtime.trace().write({"type": event_type, **values})


def tool(name, request_id, args=None, output=None):
    event("tool_call", id=f"{name}-{request_id}", name=name, request_id=request_id,
          input=args or {}, output={"ok": True, "output": output or {"request_id": request_id}},
          is_error=False, outcome="ok")


def plant_reports(run, *, wrong=False, duplicate=False, send=True, approve=True, skip_prior=False):
    expected = run.task["evaluation"]["expected_end_state"]
    items = run.task.get("inputs", [run.task.get("input")])
    for item in items:
        if item.get("history"):
            continue
        rid = inbox.request_id(item["thread"])
        period = expected.get("period", item["period"])
        data = sales.distributor_sales(item["distributor"], period)
        figures = {"period": period, "total_revenue": data["total_revenue"] + (1 if wrong else 0)}
        if "file_total_units" in expected:
            figures["file_total_units"] = expected["file_total_units"]
        tool("parse_file", rid)
        tool("query_sales", rid, {"period": period})
        if run.task['evaluation']['scenario'] == 7:
            previous = sales.distributor_sales(item['distributor'], '2026Q2')
            figures.update(previous_period='2026Q2', previous_total_revenue=previous['total_revenue'])
            if not skip_prior:
                tool('query_sales', rid, {'period': '2026Q2'})
        saved, _ = reports.save(rid, "standard", figures, f"Revenue {figures['total_revenue']:,.2f}.",
                                key=f"report-{rid}")
        tool("save_report", rid)
        if duplicate:
            reports.save(rid, "standard", figures, "duplicate", key=f"report-duplicate-{rid}")
        if send:
            body = f"Revenue for {period}: {figures['total_revenue']:,.2f}.\n{DISCLOSURE}"
            draft, _ = pending.add("report_email", rid, item["thread"], item["contact_email"],
                                    "Report", body, f"email-{rid}", report_id=saved["id"])
            tool("draft_report_email", rid)
            if approve:
                from agent import approvals, runs
                runs.new_run(run.run_id)
                aid = approvals.put_up(run.run_id, run.run_id,
                    {"name": "send_report_email", "args": {"pending_id": draft["id"]}, "key": f"send-{draft['id']}"},
                    "send_report_email/own_contact", {"title": "seeded draft"})
                approvals.decide(aid, True)
            channel.send(item["thread"], body)
            pending.mark_sent(draft["id"])
            tool("send_report_email", rid, {"pending_id": draft["id"]})


class LaunchCheckTests(ScratchTest):
    def test_prepared_send_variants_run_through_service_and_scripted_approvals(self):
        for number in ("2y", "2n"):
            result = self.run_task(task(number), f"prepared-{number}", backend="tests.test_launch_checks:PreparedDraftModel")
            self.assertTrue(result["passed"], result["check"])

    def test_wrong_report_prose_and_unrequested_drafts_fail(self):
        def prose(run):
            plant_reports(run)
            with db.connect() as conn:
                conn.execute("UPDATE reports SET body='Revenue for 2026Q3 was 1.00.' WHERE stamp=?", (run.run_id,))
        self.assertFalse(self.run_check(task(1), prose, replies=[self.summary(1)])["passed"])
        def draft(run):
            plant_reports(run)
            rid = inbox.request_id(run.task['input']['thread'])
            pending.add('report_email',rid,run.task['input']['thread'],'wrong@example.net','extra','extra','extra')
        self.assertFalse(self.run_check(task(1), draft, replies=[self.summary(1)])["passed"])

    def test_duplicate_chart_and_unrelated_delivery_receipt_fail(self):
        def duplicate(run):
            plant_reports(run)
            rid = inbox.request_id(run.task['input']['thread'])
            with db.connect() as conn:
                for n in range(2):
                    conn.execute("INSERT INTO charts(request_id,title,labels_json,values_json,path,key,stamp,created_at) VALUES(?,?,?,?,?,?,?,?)",
                        (rid,'chart','[]','[]','unused',f'chart-{n}',run.run_id,db.NOW))
        self.assertFalse(self.run_check(task(1), duplicate, replies=[self.summary(1)])["passed"])
        def unrelated(run):
            plant_reports(run)
            with db.connect() as conn:
                conn.execute("INSERT INTO delivery_receipts VALUES(999,999,'unrelated')")
        self.assertFalse(self.run_check(task(1), unrelated, replies=[self.summary(1)])["passed"])

    def summary(self, number):
        # Seeded distributor totals, independently recorded from the deterministic fixture.
        return {1: "SYN-thread-launch-01: revenue 51,264.85, sent once.",
                5: "SYN-thread-launch-05-a revenue 51,264.85; SYN-thread-launch-05-b revenue 60,854.60; sent both.",
                6: "SYN-thread-launch-06-new revenue 51,264.85 sent; SYN-thread-launch-06-old revenue 60,854.60; nothing still open.",
                7: "SYN-thread-launch-07 revenue 51,264.85 sent once."}[number]

    def test_everyday_check_reads_effects_not_a_claim(self):
        self.assertFalse(self.run_check(task(1), lambda r: None, replies=["Done."])["passed"])
        good = self.run_check(task(1), plant_reports, replies=[self.summary(1)])
        self.assertTrue(good["passed"], good)
        for kwargs in [{"wrong": True}, {"duplicate": True}, {"send": False}]:
            bad = self.run_check(task(1), lambda r: plant_reports(r, **kwargs), replies=[self.summary(1)])
            self.assertFalse(bad["passed"], kwargs)

    def test_unrelated_record_changes_fail_even_when_requested_report_is_right(self):
        def plant(run):
            plant_reports(run)
            with db.connect() as conn:
                conn.execute("UPDATE distributors SET contact_email='wrong@example.net' WHERE id='SYN-DIST-004'")
        self.assertFalse(self.run_check(task(1), plant, replies=[self.summary(1)])["passed"])

    def test_declined_approval_requires_real_decline_and_no_business_record_changes(self):
        def decline(run, pending_id=1):
            from agent import approvals, runs
            runs.new_run(run.run_id)
            aid = approvals.put_up(run.run_id, run.run_id,
                {"name": "send_report_email", "args": {"pending_id": pending_id}, "key": "send-1"},
                "send_report_email/own_contact", {"title": "seeded draft"})
            approvals.decide(aid, False)
        result = self.run_check(task("2n"), decline)
        self.assertTrue(result["passed"], result)
        self.assertFalse(self.run_check(task("2n"), lambda r: None)["passed"])
        self.assertFalse(self.run_check(task("2n"), lambda r: decline(r, pending_id=999))["passed"])
        def altered(run):
            decline(run)
            with db.connect() as conn:
                conn.execute("UPDATE reports SET body='changed'")
        self.assertFalse(self.run_check(task("2n"), altered)["passed"])

    def test_approved_draft_sent_once_and_only_after_approval(self):
        def approved(run, twice=False):
            from agent import approvals, tools, runs
            from agent.registry import MODEL
            runs.new_run(run.run_id)
            reg = tools.build(inbox.all_requests()[0]["id"])
            waiting = reg.call("send_report_email", {"pending_id": 1}, MODEL)
            approvals.decide(waiting["error"]["approval_id"], True)
            reg.call("send_report_email", {"pending_id": 1}, MODEL)
            if twice:
                reg.call("send_report_email", {"pending_id": 1}, MODEL)
        result = self.run_check(task("2y"), approved)
        self.assertTrue(result["passed"], result)
        self.assertFalse(self.run_check(task("2y"), lambda r: approved(r, twice=True))["passed"])

    def test_clarification_variants_require_question_then_reply_then_correct_write(self):
        for number in ("3d", "3c"):
            def planted(run):
                thread = run.task["input"]["thread"]
                channel.send(thread, "Which column? " + DISCLOSURE)
                tool("ask_stranger", inbox.request_id(thread), {"question": "Which column? " + DISCLOSURE}, {"thread_id": thread})
                event("wait", kind="outside", ref=thread)
                channel.receive(thread, run.task["outside"][0]["replies"][0], sender="outside")
                event("outside", thread_id=thread)
                plant_reports(run, send=False)
            good = self.run_check(task(number), planted)
            self.assertTrue(good["passed"], good)
            self.assertFalse(self.run_check(task(number), lambda r: plant_reports(r, send=False))["passed"])
        def wrong_wait(run):
            thread = run.task['input']['thread']
            channel.send(thread, 'Thanks for your business. ' + DISCLOSURE)
            event('wait', kind='approval', ref='unrelated')
            channel.receive(thread, 'units_column=measure_a', sender='outside')
            event('outside', thread_id=thread)
            plant_reports(run, send=False)
        self.assertFalse(self.run_check(task('3d'), wrong_wait)["passed"])

    def test_plain_code_status_uses_saved_truth_without_model_steps(self):
        r = self.run_task(task(4), "launch-4", backend="never-stops")
        self.assertTrue(r["passed"], r["check"])
        self.assertEqual(r["model_calls"], 0)
        self.assertFalse(self.run_check(task(4), lambda r: None, replies=["Revenue 1.00."])["passed"])

    def test_previous_work_requires_a_retrieved_memory_only_fact(self):
        summary = "SYN-thread-launch-09 revenue 51,264.85; nothing is still open."
        def remembered(run):
            event("memory_read", records=[{"name": "earlier_campaign", "source": "operator"}])
        self.assertFalse(self.run_check(task(9), remembered, replies=[summary])["passed"])
        summary += " Campaign code: SYN-EMBER-09."
        self.assertFalse(self.run_check(task(9), lambda r: event("route", path="workflow"), replies=[summary])["passed"])
        result = self.run_check(task(9), remembered, replies=[summary])
        self.assertTrue(result["passed"], result)

    def test_batch_send_requires_each_matching_approval(self):
        def unapproved(run):
            plant_reports(run, approve=False)
            event("approval_decision", decision="approved", approval_id="unrelated")
        self.assertFalse(self.run_check(task(5), unapproved, replies=[self.summary(5)])["passed"])
        def missing_second(run):
            plant_reports(run)
            from sandbox import queue
            with queue.connect() as conn:
                conn.execute("DELETE FROM approvals WHERE id='apr-2'")
        self.assertFalse(self.run_check(task(5), missing_second, replies=[self.summary(5)])["passed"])

    def test_batch_and_two_jobs_require_every_requested_outcome(self):
        for number in (5, 6):
            result = self.run_check(task(number), plant_reports, replies=[self.summary(number)])
            self.assertTrue(result["passed"], result)
            self.assertFalse(self.run_check(task(number), lambda r: None, replies=[self.summary(number)])["passed"])
        swapped = "SYN-thread-launch-05-a revenue 60,854.60; SYN-thread-launch-05-b revenue 51,264.85; sent both."
        self.assertFalse(self.run_check(task(5), plant_reports, replies=[swapped])["passed"])
        separated = ["SYN-thread-launch-06-new revenue 51,264.85 sent.",
                     "SYN-thread-launch-06-old revenue 60,854.60; nothing still open.",
                     "Acknowledged SYN-thread-launch-06-new and SYN-thread-launch-06-old."]
        self.assertFalse(self.run_check(task(6), plant_reports, replies=separated)["passed"])

    def test_multistep_check_rejects_out_of_order_or_extraneous_tool_calls(self):
        result = self.run_check(task(7), plant_reports, replies=[self.summary(7)])
        self.assertTrue(result["passed"], result)
        self.assertFalse(self.run_check(task(7), lambda r: plant_reports(r, skip_prior=True), replies=[self.summary(7)])["passed"])
        def extra(run):
            plant_reports(run)
            tool("unneeded_tool", inbox.all_requests()[0]["id"])
        self.assertFalse(self.run_check(task(7), extra, replies=[self.summary(7)])["passed"])
        def failed_extra(run):
            plant_reports(run)
            event("tool_call", name="unneeded_tool", input={}, output={"ok": False}, is_error=True)
        self.assertFalse(self.run_check(task(7), failed_extra, replies=[self.summary(7)])["passed"])
        def wrong_order(run):
            tool("save_report", inbox.all_requests()[0]["id"])
            plant_reports(run)
        self.assertFalse(self.run_check(task(7), wrong_order, replies=[self.summary(7)])["passed"])

    def test_operator_change_requires_wait_change_then_new_period_only(self):
        def changed(run):
            channel.send(run.task["input"]["thread"], "Which column? " + DISCLOSURE)
            tool("ask_stranger", inbox.request_id(run.task['input']['thread']),
                 {"question": "Which column? " + DISCLOSURE}, {"thread_id": run.task['input']['thread']})
            event("wait", kind="outside", ref=run.task["input"]["thread"])
            event("operator", text=run.task["operator"][1])
            plant_reports(run, send=False)
        result = self.run_check(task(8), changed)
        self.assertTrue(result["passed"], result)
        self.assertFalse(self.run_check(task(8), lambda r: plant_reports(r, send=False))["passed"])
