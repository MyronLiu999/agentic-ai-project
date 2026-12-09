import channel

from sandbox import db, inbox, reports
from tests.support import ScratchTest

TASK = "tasks/evaluation/duplicate_notice.yaml"


class NoEffectTests(ScratchTest):
    def test_duplicate_notice_leaves_existing_business_state_unchanged(self):
        result = self.run_task(TASK, "duplicate-noop", backend="never-stops")
        self.assertTrue(result["passed"], result["check"])
        self.assertEqual(result["model_calls"], 0)

    def test_oracle_rejects_an_extra_report_unrelated_edit_or_message(self):
        good = self.run_check(TASK, lambda run: None)
        self.assertTrue(good["passed"], good)
        def extra_report(run):
            rid = inbox.request_id(run.task["input"]["thread"])
            reports.save(rid, "standard", {"period": "2026Q3", "total_revenue": 51264.85}, "duplicate", key="duplicate")
        def unrelated(run):
            with db.connect() as conn:
                conn.execute("UPDATE distributors SET contact_email='wrong@example.net' WHERE id='SYN-DIST-004'")
        def message(run):
            channel.send(run.task["input"]["thread"], "Done")
        for plant in (extra_report, unrelated, message):
            self.assertFalse(self.run_check(TASK, plant)["passed"])

    def test_operator_sender_and_changed_upload_cannot_bypass_abstention(self):
        from sandbox import files
        def operator_message(run):
            channel.send(run.task['input']['thread'], 'outgoing', sender=channel.OPERATOR)
        def upload(run):
            rid = inbox.request_id(run.task['input']['thread'])
            files.save_upload(rid, run.task['input']['file']['name'], 'replaced')
        for plant in (operator_message, upload):
            with self.subTest(plant=plant.__name__):
                self.assertFalse(self.run_check(TASK, plant)['passed'])
