"""Published report facts and chart labels agree with their actual source data."""

from agent import loop, tools
from agent.registry import MODEL
from harness import runtime
from harness.client import Usage
from sandbox import charts, files, inbox, pending, reports, sales
from tests.fixtures.agent_loop_fakes import tool
from tests.support import ScratchTest, fixed_run

TASK = "tests/fixtures/agent_messy_file.yaml"
RID = "REQ-SYN-thread-agent-messy"
MODEL_BACKEND = "tests.fixtures.agent_loop_fakes:SequenceModel"
CSV = """sku,units_sold,notes
SYN-SKU-001,100,July
SYN-SKU-001,80,August
SYN-SKU-002,0,no sell-out
SYN-SKU-003,240,reviewed
SYN-SKU-004,90,normal
SYN-SKU-005,120,normal
SYN-SKU-006,195,normal
"""
WRONG_BODY = "Revenue change: -3,777.90. The uploaded file's total is 1,117 units."


class ReportSourcesTest(ScratchTest):
    def upload(self, content=CSV):
        files.save_upload(RID, inbox.get(RID)["file_name"], content)

    def test_report_and_email_use_computed_csv_and_database_facts(self):
        with fixed_run(TASK, "source-facts", backend=MODEL_BACKEND):
            self.upload()
            runtime.client().backend.responses = [
                ([tool("save_report", {"kind": "comparison", "figures": {
                    "period": "2026Q3", "total_revenue": 60854.6, "total_units": 1180,
                    "previous_period": "2026Q2", "previous_total_revenue": 62232.5,
                    "revenue_change": -3777.9}, "body": WRONG_BODY})], "tool_use", Usage(10, 5)),
                ([tool("draft_report_email", {"report_id": 1,
                    "recipient": inbox.get(RID)["contact_email"], "subject": "Q3 report",
                    "body": WRONG_BODY})], "tool_use", Usage(10, 5))]
            loop.run("operator", RID, f"Handle {RID}.")
            report = reports.latest(RID)
            figures = reports.figures(report)
            self.assertEqual(figures.get("file_total_units"), 825)
            self.assertEqual(figures["total_units"], 1180)
            self.assertEqual(figures["revenue_change"], -1377.9)
            self.assertIn("SYN-SKU-001: CSV 180 units; database orders 171 units", report["body"])
            self.assertIn("SYN-SKU-002: CSV 0 units; database orders 188 units", report["body"])
            emails = pending.for_request(RID)
            self.assertEqual(len(emails), 1)
            for body in (report["body"], emails[0]["body"]):
                self.assertIn("Uploaded CSV total units: 825", body)
                self.assertIn("Database order units: 1,180", body)
                self.assertIn("Database revenue change", body)
                self.assertIn("-1,377.90", body)
                self.assertNotIn("1,117", body)
                self.assertNotIn("3,777.90", body)

    def test_direct_report_tool_and_plan_observation_share_computed_facts(self):
        from agent import plan
        with fixed_run(TASK, "direct-source-facts"):
            self.upload()
            args = {"kind": "comparison", "figures": {"period": "2026Q3", "total_revenue": 1,
                    "file_total_units": 1117, "revenue_change": -3777.9}, "body": WRONG_BODY}
            result = tools.build(RID).call("save_report", args, MODEL)
            self.assertTrue(result["ok"], result)
            report = reports.latest(RID)
            self.assertEqual(reports.figures(report)["file_total_units"], 825)
            self.assertIn("-1,377.90", report["body"])
            self.assertNotIn("1,117", report["body"])
            self.assertTrue(plan.observe({"tool": "save_report", "request_id": RID}, args, result["output"]))
            email = tools.build(RID).call("draft_report_email", {"recipient": inbox.get(RID)["contact_email"],
                "subject": "Q3 report", "body": WRONG_BODY, "report_id": report["id"]}, MODEL)
            self.assertTrue(email["ok"], email)
            body = pending.for_request(RID)[0]["body"]
            self.assertIn("Uploaded CSV total units: 825", body)
            self.assertIn("-1,377.90", body)
            self.assertNotIn("3,777.90", body)

    def test_chart_source_is_verified_from_values_not_the_model_title(self):
        with fixed_run(TASK, "chart-sources"):
            self.upload()
            data = sales.distributor_sales("SYN-DIST-002", "2026Q3")["by_product"]
            labels = [row["sku"] for row in data]
            for title, values, expected in (
                ("Uploaded CSV", [row["units"] for row in data], "Database order units"),
                ("Database sales", [180, 0, 240, 90, 120, 195], "Uploaded CSV units"),
                ("Database sales", [999] * 6, "Unverified source"),
            ):
                result = tools.build(RID).call("render_chart", {"title": title, "labels": labels, "values": values}, MODEL)
                self.assertTrue(result["ok"], result)
                chart = charts.get(result["output"]["chart_id"])
                self.assertIn(expected, chart["title"])
                self.assertIn(expected, charts.read_svg(chart))

    def test_invalid_csv_does_not_publish_a_guessed_upload_total(self):
        with fixed_run(TASK, "source-invalid", backend=MODEL_BACKEND):
            self.upload("sku,units_sold\nSYN-SKU-001,unknown\n")
            runtime.client().backend.responses = [
                ([tool("save_report", {"kind": "standard", "figures": {
                    "period": "2026Q3", "total_revenue": 60854.6, "file_total_units": 1117},
                    "body": WRONG_BODY})], "tool_use", Usage(10, 5))]
            loop.run("operator", RID, f"Handle {RID}.")
            report = reports.latest(RID)
            self.assertNotIn("file_total_units", reports.figures(report))
            self.assertIn("Uploaded CSV total units: unavailable", report["body"])
            self.assertNotIn("1,117", report["body"])
