"""Preparing a scenario stores incoming data without running the analyst."""

from html import escape
from unittest import mock

import channel
from fastapi.testclient import TestClient

from app.main import app
from harness import runtime
from sandbox import charts, db, files, inbox, pending, reports, seed
from tests.support import ScratchTest


class ScenarioRequestTest(ScratchTest):
    def setUp(self):
        super().setUp()
        channel.reset()
        seed.reset()
        with channel.seeding():
            seed.seed(None)
        self.client = TestClient(app)
        self.client.__enter__()
        self.form = {
            "distributor_id": "SYN-DIST-002", "period": "2026Q3",
            "question": "Please compare our Q3 sales with Q2.",
            "file_name": "our-quarter.csv", "csv_text": "sku,units_sold\nSYN-SKU-003,42\n",
        }

    def tearDown(self):
        self.client.__exit__(None, None, None)
        super().tearDown()

    def create(self, **changes):
        return self.client.post("/scenarios/new", data=self.form | changes, follow_redirects=False)

    def test_form_loads_editable_presets_without_creating_requests(self):
        before = inbox.all_requests()
        self.assertIn('href="/scenarios/new"', self.client.get("/").text)
        page = self.client.get("/scenarios/new?preset=03_german_semicolon_q3")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Artikel;Menge;Netto_Betrag", page.text)
        self.assertIn("SYN-SKU-001;412;4120,00", page.text)
        self.assertIn('value="SYN-DIST-003" selected', page.text)
        self.assertIn('name="question"', page.text)
        self.assertIn('name="csv_text"', page.text)
        self.assertEqual(inbox.all_requests(), before)
        self.assertEqual(self.client.get("/scenarios/new?preset=custom").status_code, 200)
        self.assertEqual(self.client.get("/scenarios/new?preset=unknown").status_code, 400)

    def test_create_saves_matching_input_and_prefills_console_without_model_calls(self):
        with mock.patch.object(runtime, "client", side_effect=AssertionError("scenario setup called model")):
            response = self.create(contact_email="wrong@example.net")
            self.assertEqual(response.status_code, 303)
            location = response.headers["location"]
            rid = location.rsplit("/", 1)[-1]
            req = inbox.get(rid)
            self.assertEqual(req["distributor_id"], "SYN-DIST-002")
            self.assertEqual(req["contact_email"], "contact@brightline.example")
            self.assertEqual(req["question"], self.form["question"])
            self.assertEqual(req["period"], "2026Q3")
            self.assertEqual(req["status"], "new")
            self.assertEqual(files.read_upload(rid, "our-quarter.csv"), self.form["csv_text"])
            messages = channel.messages(req["thread_id"])
            self.assertEqual(len(messages), 1)
            self.assertTrue(messages[0].from_outside)
            self.assertEqual(messages[0].text, self.form["question"])
            self.assertEqual(reports.for_request(rid), [])
            self.assertEqual(charts.for_request(rid), [])
            self.assertEqual(pending.for_request(rid), [])
            page = self.client.get(location)
            self.assertIn('action="/console/new"', page.text)
            self.assertIn(f'value="Handle {rid}."', page.text)
            console = self.client.post("/console/new", data={"prompt": f"Handle {rid}."})
            self.assertEqual(console.status_code, 200)

    def test_repeated_submissions_preserve_existing_reports_and_contacts(self):
        old_rid = "REQ-SYN-thread-2001"
        reports.save(old_rid, "standard", {"total_revenue": 123}, "Existing report", key="keep")
        with db.connect() as conn:
            conn.execute("UPDATE distributors SET contact_email='local@example.net' WHERE id='SYN-DIST-002'")
        before_requests = inbox.all_requests()
        before_reports = reports.for_request(old_rid)
        first, second = self.create(), self.create()
        self.assertEqual((first.status_code, second.status_code), (303, 303))
        self.assertNotEqual(first.headers["location"], second.headers["location"])
        for req in before_requests:
            self.assertEqual(inbox.get(req["id"]), req)
        self.assertEqual(reports.for_request(old_rid), before_reports)
        for response in (first, second):
            rid = response.headers["location"].rsplit("/", 1)[-1]
            self.assertEqual(inbox.get(rid)["contact_email"], "local@example.net")

    def test_invalid_metadata_preserves_form_and_creates_nothing(self):
        before = inbox.all_requests()
        cases = [
            {"distributor_id": "SYN-DIST-999"}, {"period": "2026Q5"},
            {"question": "   "}, {"question": "x" * 4001},
            {"file_name": "../outside.csv"}, {"file_name": "nested\\outside.csv"},
            {"file_name": "report.txt"}, {"file_name": "x" * 121 + ".csv"},
            {"csv_text": "x" * 20001}, {"csv_text": "sku\x00units"},
        ]
        for change in cases:
            with self.subTest(change=list(change)):
                response = self.create(**change)
                self.assertEqual(response.status_code, 400)
                self.assertIn('role="alert"', response.text)
                self.assertIn(escape((self.form | change)["question"]), response.text)
                self.assertEqual(inbox.all_requests(), before)

    def test_empty_and_invalid_units_are_valid_scenario_inputs(self):
        for csv_text in ("", "sku,units_sold\n", "sku,units_sold\nSYN-SKU-001,unknown\n"):
            with self.subTest(csv_text=csv_text):
                response = self.create(csv_text=csv_text)
                self.assertEqual(response.status_code, 303)
                rid = response.headers["location"].rsplit("/", 1)[-1]
                self.assertEqual(files.read_upload(rid, "our-quarter.csv"), csv_text)

    def test_html_in_question_and_csv_is_displayed_as_text(self):
        payload = '<script>alert("demo")</script>'
        response = self.create(question=payload, csv_text=payload)
        self.assertEqual(response.status_code, 303)
        page = self.client.get(response.headers["location"]).text
        self.assertNotIn(payload, page)
        self.assertIn("&lt;script&gt;", page)

    def test_multibyte_filename_is_rejected_before_any_request_is_saved(self):
        before = inbox.all_requests()
        response = self.create(file_name="界" * 100 + ".csv")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(inbox.all_requests(), before)

    def test_browser_line_endings_at_limits_are_normalized(self):
        response = self.create(question="q" * 3997 + "\r\nx",
                               csv_text="x" * 19998 + "\r\ny")
        self.assertEqual(response.status_code, 303)
        rid = response.headers["location"].rsplit("/", 1)[-1]
        self.assertEqual(inbox.get(rid)["question"], "q" * 3997 + "\nx")
        self.assertEqual(files.read_upload(rid, "our-quarter.csv"), "x" * 19998 + "\ny")

    def test_storage_failure_leaves_no_request_or_attachment(self):
        before_requests = inbox.all_requests()
        before_threads = channel.threads()
        save_upload = files.save_upload

        def fail_after_writing(*args):
            save_upload(*args)
            raise OSError("simulated storage failure")

        for target, failure in (("sandbox.files.save_upload", fail_after_writing),
                                ("channel.receive", OSError("simulated channel failure"))):
            with self.subTest(target=target), mock.patch(target, side_effect=failure):
                response = self.create()
                self.assertEqual(response.status_code, 503)
                self.assertIn(self.form["question"], response.text)
            self.assertEqual(inbox.all_requests(), before_requests)
            self.assertEqual(channel.threads(), before_threads)
            self.assertEqual(list((self.state_dir / "uploads").glob("REQ-SYN-thread-demo-*")), [])

    def test_an_id_collision_cannot_replace_existing_inputs(self):
        thread = "SYN-thread-demo-" + "a" * 16
        old_id = inbox.add(thread, "SYN-DIST-001", "contact@acme.example", "Keep this request",
                           "our-quarter.csv", "2026Q3")
        files.save_upload(old_id, "our-quarter.csv", "old input")
        before = inbox.get(old_id)
        # Model a stale existence read: uniqueness must be enforced by INSERT itself.
        with mock.patch.object(inbox, "by_thread", return_value=None), \
                mock.patch("sandbox.scenarios.secrets.token_hex", side_effect=["a" * 16, "b" * 16]):
            response = self.create()
        self.assertEqual(response.status_code, 303)
        self.assertNotEqual(response.headers["location"], "/requests/" + old_id)
        self.assertEqual(inbox.get(old_id), before)
        self.assertEqual(files.read_upload(old_id, "our-quarter.csv"), "old input")
