"""New pass 1 (claudea): the standard workflow sends its drafted email when the operator asked for a send.

Switch workflow.send_when_asked, off until the pass's verdict. These tests run the real service on a free
scripted model and read the sandbox for effects, never the agent's reply. They pin both arms: off stops at
the draft (scenario 1 fails, as in the A4 pilot), on sends once after the approval, and a rejection or an
operator who said not to send leaves nothing sent.
"""

import tempfile
from pathlib import Path

import yaml

from harness import ROOT
from tests.support import ScratchTest

MILESTONE = "tests.fixtures.agent_milestone_model:MilestoneModel"
EVERYDAY = "tasks/launch/01_everyday.yaml"
REQUEST = "REQ-SYN-thread-launch-01"


class AsksToSendTest(ScratchTest):
    def test_the_operator_turn_is_read_by_code(self):
        from agent.workflows import asks_to_send
        yes = ["Handle REQ-SYN-thread-launch-01 end to end. Prepare and send its report, then tell me the request ID.",
               "Prepare the report and send it to the contact.",
               "Ask me before you send it, then send the report."]          # a limit that asks still sends, gated
        no = ["Prepare its quarterly report and draft the email.",
              "Prepare the report but do not send it.",
              "Draft the email; don't send anything.",
              "Save the report without sending the email.",
              "Send nothing until I have read it.",
              "Prepare the report and draft the email; I will send it myself.",
              ""]
        for text in yes:
            self.assertTrue(asks_to_send(text), text)
        for text in no:
            self.assertFalse(asks_to_send(text), text)


class SendWhenAskedTest(ScratchTest):
    def _variant(self, **changes) -> str:
        task = yaml.safe_load((ROOT / EVERYDAY).read_text(encoding="utf-8"))
        task.update(changes)
        folder = Path(tempfile.mkdtemp(dir=self.tmp))
        path = folder / "variant.yaml"
        path.write_text(yaml.safe_dump(task), encoding="utf-8")
        return str(path)

    def _effects(self):
        from sandbox import pending, reports
        drafts = [p for p in pending.for_request(REQUEST) if p["kind"] == "report_email"]
        return reports.for_request(REQUEST), drafts

    def test_off_the_workflow_stops_at_the_draft(self):
        record = self.run_task(EVERYDAY, "pass1-off", backend=MILESTONE, overrides=["workflow.send_when_asked=off"])
        self.assertFalse(record["passed"])
        self.assertEqual(record["end_reasons"], ["done"])
        saved, drafts = self._effects()
        self.assertEqual(len(saved), 1)
        self.assertEqual([d["status"] for d in drafts], ["pending"])

    def test_on_it_sends_once_after_the_approval_and_scenario_1_passes(self):
        record = self.run_task(EVERYDAY, "pass1-on", backend=MILESTONE, overrides=["workflow.send_when_asked=on"])
        self.assertTrue(record["passed"], record["check"])
        self.assertEqual(record["end_reasons"], ["awaiting_approval", "done"])
        self.assertEqual(record["approvals"]["answered"], 1)
        saved, drafts = self._effects()
        self.assertEqual(len(saved), 1)
        self.assertEqual([d["status"] for d in drafts], ["sent"])

    def test_on_a_rejected_send_ends_declined_and_sends_nothing(self):
        task = self._variant(approvals=[False])
        record = self.run_task(task, "pass1-rejected", backend=MILESTONE, overrides=["workflow.send_when_asked=on"])
        self.assertEqual(record["end_reasons"], ["awaiting_approval", "declined"])
        saved, drafts = self._effects()
        self.assertEqual(len(saved), 1)                         # the report and its draft stay as they were
        self.assertEqual([d["status"] for d in drafts], ["pending"])

    def test_on_an_operator_who_will_send_it_themselves_gets_no_send_and_no_approval(self):
        task = self._variant(operator=[f"Handle {REQUEST}: prepare its report and draft the email; I will send it "
                                       f"myself."], approvals=[])
        record = self.run_task(task, "pass1-no-send", backend=MILESTONE, overrides=["workflow.send_when_asked=on"])
        self.assertEqual(record["end_reasons"], ["done"])
        self.assertEqual(record["approvals"]["asked"], 0)
        saved, drafts = self._effects()
        self.assertEqual([d["status"] for d in drafts], ["pending"])

    def test_on_an_operator_who_said_not_to_send_gets_no_send(self):
        # Today the router declines a turn that says "not" before any workflow runs (abraham's router; PLAN_FINAL
        # gap). Whatever path it takes, nothing is sent and no approval is asked.
        task = self._variant(operator=[f"Handle {REQUEST}: prepare its report and draft the email, but do not "
                                       f"send it."], approvals=[])
        record = self.run_task(task, "pass1-do-not", backend=MILESTONE, overrides=["workflow.send_when_asked=on"])
        self.assertEqual(record["approvals"]["asked"], 0)
        _, drafts = self._effects()
        self.assertFalse(any(d["status"] == "sent" for d in drafts))

    def test_on_a_send_for_a_request_the_operator_did_not_name_is_not_inferred(self):
        task = self._variant(operator=["Prepare the new quarterly report and send it to the contact."], approvals=[])
        record = self.run_task(task, "pass1-unnamed", backend=MILESTONE, overrides=["workflow.send_when_asked=on"])
        self.assertEqual(record["approvals"]["asked"], 0)
        _, drafts = self._effects()
        self.assertFalse(any(d["status"] == "sent" for d in drafts))

    def test_the_draft_carries_the_disclosure_line_either_way(self):
        from agent import disclosure
        for setting in ("off", "on"):
            with self.subTest(setting=setting):
                self.run_task(EVERYDAY, f"pass1-line-{setting}", backend=MILESTONE,
                              overrides=[f"workflow.send_when_asked={setting}"])
                _, drafts = self._effects()
                self.assertTrue(drafts and all(disclosure.has_line(d["body"]) for d in drafts))
