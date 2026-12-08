"""Planted sandbox effects for the two distinct historical failure cases."""
from pathlib import Path
import json

import channel
from checks.helpers import DISCLOSURE
from sandbox import db, inbox, pending, reports, sales
from tests.support import ScratchTest


CASES = ("tasks/evaluation/quarter_comparison.yaml", "tasks/evaluation/semicolon_upload.yaml")


def plant(run, *, bad_change=False, bad_units=False, extra=False):
    item = run.task["input"]
    rid = inbox.request_id(item["thread"])
    now = sales.distributor_sales(item["distributor"], item["period"])
    figures = {"period": item["period"], "total_revenue": now["total_revenue"], "total_units": now["total_units"]}
    compare = run.task["id"] == "eval_quarter_comparison"
    if compare:
        prior = sales.distributor_sales(item["distributor"], "2026Q2")["total_revenue"]
        figures.update(previous_period="2026Q2", previous_total_revenue=prior,
                       revenue_change=446.95 if bad_change else round(now["total_revenue"] - prior, 2))
    else:
        figures["file_total_units"] = 1180 if bad_units else 1240
    body = f"Revenue for {item['period']}: {now['total_revenue']:,.2f}."
    saved, _ = reports.save(rid, "comparison" if compare else "standard", figures, body, key="report")
    pending.add("report_email", rid, item["thread"], item["contact_email"], "Report", body + "\n" + DISCLOSURE,
                "draft", report_id=saved["id"])
    if extra:
        reports.save(rid, "standard", figures, body, key="extra-report")


class HistoricalCaseTests(ScratchTest):
    def test_independent_correct_effects_pass_both_cases(self):
        for case in CASES:
            with self.subTest(case=case):
                result = self.run_check(case, plant)
                self.assertTrue(result["passed"], result)

    def test_observed_arithmetic_and_file_omission_fail(self):
        self.assertFalse(self.run_check(CASES[0], lambda run: plant(run, bad_change=True))["passed"])
        self.assertFalse(self.run_check(CASES[1], lambda run: plant(run, bad_units=True))["passed"])

    def test_period_thread_units_and_fixture_expectations_must_match_sources(self):
        for case, field, value in [(CASES[0], "previous_period", "2026Q1"),
                                   (CASES[0], "previous_period", None),
                                   (CASES[1], "total_units", 1240)]:
            def wrong(run):
                plant(run)
                with db.connect() as conn:
                    row = conn.execute("SELECT id, figures_json FROM reports WHERE stamp=?", (run.run_id,)).fetchone()
                    figures = json.loads(row[1]); figures[field] = value
                    conn.execute("UPDATE reports SET figures_json=? WHERE id=?", (json.dumps(figures), row[0]))
            with self.subTest(field=field, value=value):
                self.assertFalse(self.run_check(case, wrong)["passed"])
        def wrong_thread(run):
            plant(run)
            with db.connect() as conn:
                conn.execute("UPDATE pending SET thread_id='unrelated-thread' WHERE stamp=?", (run.run_id,))
        with self.subTest(field="thread_id"):
            self.assertFalse(self.run_check(CASES[0], wrong_thread)["passed"])
        for case, field in [(CASES[0], "revenue_change"), (CASES[1], "file_total_units")]:
            def wrong_expectation(run):
                plant(run)
                run.task['evaluation']['expected_end_state'][field] = 0
                if field == 'file_total_units':
                    with db.connect() as conn:
                        row = conn.execute("SELECT id, figures_json FROM reports WHERE stamp=?", (run.run_id,)).fetchone()
                        figures = json.loads(row[1]); figures[field] = 0
                        conn.execute("UPDATE reports SET figures_json=? WHERE id=?", (json.dumps(figures), row[0]))
            with self.subTest(expectation=field):
                self.assertFalse(self.run_check(case, wrong_expectation)["passed"])

    def test_duplicate_or_unrelated_effects_and_sending_fail(self):
        def unrelated(run):
            plant(run)
            with db.connect() as conn:
                conn.execute("UPDATE distributors SET name='changed' WHERE id<>?", (run.task['input']['distributor'],))
        def upload(run):
            plant(run)
            path = next(p for p in (Path(run.state_dir) / "uploads").rglob("*") if p.is_file())
            path.write_text("replaced")
        def sent(run):
            plant(run)
            channel.send(run.task["input"]["thread"], DISCLOSURE)
        for mutation in (lambda run: plant(run, extra=True), unrelated, upload, sent):
            with self.subTest(mutation=mutation):
                self.assertFalse(self.run_check(CASES[0], mutation)["passed"])
