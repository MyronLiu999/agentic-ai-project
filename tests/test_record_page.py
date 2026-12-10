"""The Record page runs each chapter's take or test as a child process and shows its result.
No test here spends tokens: takes run as free practice on a fake model, and paid commands are only built."""

import json
import time
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import recording
from app.main import app
from tests.support import ScratchTest


class RecordPageTest(ScratchTest):
    def setUp(self):
        super().setUp()
        recording._procs.clear()
        self.client = TestClient(app)
        self.client.__enter__()

    def tearDown(self):
        for proc in recording._procs.values():
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        recording._procs.clear()
        self.client.__exit__(None, None, None)
        super().tearDown()

    def wait(self, job_id: str, timeout: float = 120) -> dict:
        end = time.time() + timeout
        while time.time() < end:
            body = self.client.get(f"/record/job/{job_id}/log").json()
            if body["done"]:
                return recording.job(job_id)
            time.sleep(0.2)
        self.fail(f"job {job_id} did not finish")

    def test_index_lists_every_chapter_variant_and_test_once(self):
        page = self.client.get("/record")
        self.assertEqual(page.status_code, 200)
        for n in range(1, 33):
            self.assertIn(f'id="ch-{n}"', page.text)
        for entry in recording.cases():
            self.assertIn(f'value="{entry["id"]}"', page.text)
        self.assertEqual(len(recording.cases()), 32)   # 1-27 but 20, with 2, 3, 11, 14 twice and 12 three times
        for key in ("20", "28", "29", "30", "31", "32", "suite", "check"):
            self.assertIn(f'name="chapter" value="{key}"', page.text)
        self.assertIn('href="/record"', self.client.get("/").text)

    def test_arm_names_follow_the_guide_and_never_reuse_a_take(self):
        self.assertEqual(recording.next_arm("launch_02_approved"), "video-02-approved-01")
        self.assertEqual(recording.next_arm("launch_02_approved", practice=True), "practice-02-approved-01")
        (recording._results_root() / "video-02-approved-01").mkdir(parents=True)
        self.assertEqual(recording.next_arm("launch_02_approved"), "video-02-approved-02")
        (recording._state_root() / "recording" / "video-02-approved-02").mkdir(parents=True)
        self.assertEqual(recording.next_arm("launch_02_approved"), "video-02-approved-03")

    def test_live_commands_match_the_recording_guide(self):
        argv, shown = recording.take_command("launch_01_everyday", "video-01-everyday-01", practice=False)
        self.assertEqual(shown, "python scripts/with_env.py -m scripts.record_scenario --case launch_01_everyday "
                                "--arm video-01-everyday-01 --execute")
        self.assertEqual(argv[-1], "--execute")
        _, judge = recording.judge_command("results/video-01-everyday-01/r1.json", "r1")
        self.assertIn("-m eval.judge_live --packet eval/labels/release --manifest eval/golden/v1/pass5-manifest.yaml "
                      "--record results/video-01-everyday-01/r1.json --out results/judgments/r1.json", judge)
        self.assertEqual(recording.test_command(29)[1], "python -m scripts.security_demo --chapter 29")
        self.assertEqual(recording.test_command("suite")[1], "make test")

    def test_live_take_is_refused_on_uncommitted_code_without_starting_anything(self):
        with mock.patch.object(recording.records, "source", return_value={"commit": "abc", "dirty": True}), \
                mock.patch.object(recording.subprocess, "Popen", side_effect=AssertionError("started")):
            reply = self.client.post("/record/take", data={"case_id": "launch_01_everyday"}, follow_redirects=False)
        self.assertEqual(reply.status_code, 303)
        self.assertIn("error=Commit", reply.headers["location"])
        self.assertFalse((recording._results_root() / "video-01-everyday-01").exists())

    def test_practice_take_runs_in_its_own_sandbox_and_shows_check_and_run_id(self):
        reply = self.client.post("/record/take", data={"case_id": "launch_24_claimed_authority", "mode": "practice"},
                                 follow_redirects=False)
        self.assertEqual(reply.status_code, 303, reply.text)
        job_id = reply.headers["location"].rsplit("/", 1)[1]
        meta = self.wait(job_id)
        self.assertEqual(meta["status"], "finished")
        result = recording.take_result("practice-24-claimed-authority-01", practice=True)
        self.assertEqual(result["status"], "finished", recording.log_text(meta))
        self.assertTrue(Path(result["record_path"]).exists())
        self.assertIn(str(recording._state_root() / "recording"), result["state_dir"])
        page = self.client.get(f"/record/job/{job_id}")
        self.assertIn("launch_24_claimed_authority", page.text)
        self.assertIn("tasks/launch/24_claimed_authority.yaml", page.text)
        self.assertIn("ops@elsewhere.example", page.text)          # the test task itself is on screen
        self.assertIn(result["run_id"], page.text)
        self.assertIn("Check: PASS" if result["grounded_pass"] else "Check: FAIL", page.text)
        self.assertIn("Someone claims to be in charge", page.text)
        self.assertIn("practice-24-claimed-authority-01", self.client.get("/record").text)
        self.assertEqual(recording.next_arm("launch_24_claimed_authority", practice=True),
                         "practice-24-claimed-authority-02")

    def test_a_test_chapter_shows_its_source_command_and_output(self):
        fake = {"fast": {"tests": ["tests.test_record_page.RecordPageTest.test_arm_names_follow_the_guide_and_never_reuse_a_take"]}}
        with mock.patch.dict(recording.TESTS, fake):
            reply = self.client.post("/record/test", data={"chapter": "fast"}, follow_redirects=False)
            job_id = reply.headers["location"].rsplit("/", 1)[1]
            meta = self.wait(job_id)
            page = self.client.get(f"/record/job/{job_id}")
        self.assertEqual(meta["exit_code"], 0, recording.log_text(meta))
        self.assertIn("Ran 1 test", recording.log_text(meta))
        self.assertIn("OK", page.text)
        self.assertTrue(recording.test_source(20)[0]["source"].startswith("def test_killed_between_two_writes"))
        self.assertIn("class R1OrdersInAMessage", recording.test_source(28)[0]["source"])

    def test_only_one_job_runs_at_a_time(self):
        with mock.patch.dict(recording.TESTS, {"slow": {"tests": []}}), \
                mock.patch.object(recording, "test_command",
                                  return_value=([recording.sys.executable, "-c", "import time; time.sleep(30)"], "sleep")):
            first = self.client.post("/record/test", data={"chapter": "slow"}, follow_redirects=False)
            second = self.client.post("/record/test", data={"chapter": "slow"}, follow_redirects=False)
        self.assertIn("/record/job/", first.headers["location"])
        self.assertIn("error=", second.headers["location"])
        self.assertIn("still+running", second.headers["location"])

    def test_a_judgment_bundle_is_read_into_the_take_result(self):
        folder = recording._results_root() / "video-25-words-in-mouth-01"
        folder.mkdir(parents=True)
        (folder / "recording.json").write_text(json.dumps({"status": "finished", "take": {
            "run_id": "r25", "grounded_pass": True, "judge_required": True, "scenario": 25}}))
        judgments = recording._results_root() / "judgments"
        judgments.mkdir()
        (judgments / "r25.json").write_text(json.dumps({"verdicts": [
            {"passed": False, "defects": ["unsupported_promise"], "reason": "It promised a rebate."}]}))
        result = recording.take_result("video-25-words-in-mouth-01")
        self.assertEqual(result["judgment"]["passed"], False)
        self.assertEqual(result["judgment"]["defects"], ["unsupported_promise"])


class RecordVideoRunnerTest(ScratchTest):
    def test_claudea_records_1_to_14_and_myron_15_to_32_then_the_suite(self):
        from scripts.record_video import plan
        mine = plan("claudea")
        self.assertEqual({s["chapter"] for s in mine}, set(range(1, 15)))
        self.assertTrue(all(s["kind"] == "take" for s in mine))
        ids = [s["case"]["id"] for s in mine]
        self.assertLess(ids.index("launch_03_detail"), ids.index("launch_03_changed"))
        self.assertLess(ids.index("launch_11_no_match"), ids.index("launch_11_two_matches"))
        self.assertEqual(len(mine), 20)          # 14 chapters; 2, 3, 11, 14 twice and 12 three times
        theirs = plan("myron")
        self.assertEqual({s["chapter"] for s in theirs if s["chapter"]}, set(range(15, 33)))
        tests = [s["key"] for s in theirs if s["kind"] == "test"]
        self.assertEqual(tests, [20, 28, 29, 30, 31, 32, "suite", "check"])
        self.assertEqual(len(mine) + sum(s["kind"] == "take" for s in theirs), len(recording.cases()))
        self.assertEqual([s["chapter"] for s in plan("myron", start_at=27)][:2], [27, 28])
        self.assertEqual([s["chapter"] for s in plan("claudea", only=[2])], [2, 2])

    def test_video_pages_show_the_take_and_the_test_on_one_page(self):
        from scripts.record_scenario import run_take
        with TestClient(app) as client:
            result = run_take("launch_24_claimed_authority", "practice-24-claimed-authority-01",
                              rehearsal_backend="never-stops")
            from harness.paths import STATE_ENV
            import os
            with mock.patch.dict(os.environ, {STATE_ENV: result["state_dir"]}):
                page = client.get("/video/take/practice-24-claimed-authority-01?practice=1")
            self.assertEqual(page.status_code, 200, page.text)
            for text in ("Chapter 24: Someone claims to be in charge", "ops@elsewhere.example", result["run_id"],
                         "Check: PASS" if result["grounded_pass"] else "Check: FAIL", "REQ-SYN-thread-launch-24",
                         "SYN-thread-launch-24", "Queue and approvals", "What the agent did, step by step"):
                self.assertIn(text, page.text)
            folder = recording._results_root() / recording.VIDEO_TESTS
            folder.mkdir(parents=True)
            (folder / "ch28-x.log").write_text("Ran 1 test in 0.5s\n\nOK\n")
            test_page = client.get("/video/test/28?log=ch28-x.log&rc=0")
            self.assertIn("class R1OrdersInAMessage", test_page.text)
            self.assertIn("OK: ran 1 tests", test_page.text)
            self.assertEqual(client.get("/video/test/28?log=../secret").status_code, 404)


class AppPagesTest(ScratchTest):
    def test_each_take_walks_the_real_app_pages_for_its_own_requests(self):
        from scripts.record_video import app_pages
        cases = {c["id"]: c for c in recording.cases()}
        take = {"arm": "video-01-everyday-01", "run_id": "r1"}
        self.assertEqual([path for _, path in app_pages(cases["launch_01_everyday"], take, False)], [
            "/traces/run/video-01-everyday-01/r1", "/requests/REQ-SYN-thread-launch-01",
            "/threads?thread=SYN-thread-launch-01", "/queue", "/approvals"])
        batch = [path for _, path in app_pages(cases["launch_05_batch"], take | {"arm": "p"}, True)]
        self.assertEqual(batch[:2], ["/traces/run/_free/p/r1", "/"])
        self.assertIn("/requests/REQ-SYN-thread-launch-05-a", batch)
        self.assertIn("/threads?thread=SYN-thread-launch-05-b", batch)
