"""Operations (final project, Part 3; owner: claudea, C1-C4): spans, the spend cap, composite alerts, the
release identifier, rollback and the kill switch, each exercised on a fake model in a scratch folder.

Every effect is read from the sandbox, the spans file or the operations store, never from the agent's reply.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

from agent.registry import CODE, MODEL
from sandbox import inbox, pending, reports
from tests.support import ScratchTest, check_run, fixed_run

APPROVAL_TASK = "tasks/approval_send_report.yaml"
CRITIQUE_OFF = ["critique.report_email=off"]


def spans_of(folder: Path) -> list[dict]:
    from observability import spans
    rows = []
    for p in sorted(Path(folder).rglob("*.spans.jsonl")):
        rows.extend(spans.read(p))
    return rows


# -- C1: spans ------------------------------------------------------------------------------------------------
class SpansTest(ScratchTest):
    def test_a_run_writes_spans_beside_its_record_with_the_release_on_every_span(self):
        from observability import release
        from harness import ROOT
        record = self.run_task(APPROVAL_TASK, "spans", backend="tests.test_approval:SendsAfterApproval",
                               overrides=CRITIQUE_OFF)
        self.assertTrue(record["passed"], record["check"])
        files = list((self.tmp / "results").rglob(f"{record['run_id']}.spans.jsonl"))
        self.assertEqual(len(files), 1, "the spans sit beside the run record")
        rows = spans_of(files[0].parent)
        rel = release.current(ROOT)
        self.assertTrue(rows)
        self.assertTrue(all(s["attributes"].get("app.release.id") == rel for s in rows))
        self.assertTrue(all(s["resource"].get("service.version") == rel for s in rows))
        self.assertEqual(len({s["trace_id"] for s in rows}), 1, "one session is one trace")
        names = [s["name"] for s in rows]
        self.assertIn("invoke_agent console", names)
        self.assertIn("invoke_agent approvals", names, "the approval's turn is a turn of the same session")
        tools = [s for s in rows if s["attributes"].get("gen_ai.operation.name") == "execute_tool"]
        self.assertEqual({"query_sales", "save_report", "draft_report_email", "send_report_email"},
                         {s["attributes"]["gen_ai.tool.name"] for s in tools})
        for s in tools:                         # name, arguments (by digest), result, latency, error
            a = s["attributes"]
            self.assertIn("app.tool.args.sha256", a)
            self.assertIn("app.tool.result.sha256", a)
            self.assertIn("app.latency_s", a)
            self.assertIn("app.tool.outcome", a)
        writes = [s for s in tools if s["attributes"].get("app.state.write")]
        self.assertTrue(all(s["attributes"].get("app.state.write.key") for s in writes if
                            s["attributes"]["app.tool.outcome"] == "ok"), "every completed write carries its key")
        chats = [s for s in rows if s["attributes"].get("gen_ai.operation.name") == "chat"]
        self.assertTrue(chats)
        self.assertTrue(all(s["attributes"].get("app.context.ref", "").startswith(f"{record['run_id']}.trace.jsonl#L")
                            for s in chats), "each model call's context, by reference to the dev trace")
        self.assertTrue(all(s["attributes"].get("app.context.untrusted_sources") for s in chats),
                        "the stranger's request is an untrusted source in every agent call's context")
        terminal = [s for s in rows if s["name"] == "terminal_state"]
        self.assertTrue(terminal)
        last = terminal[-1]["attributes"]
        self.assertEqual(last["app.terminal.read_from"], "sandbox")
        self.assertEqual(last["app.terminal.reports_saved"], len(reports.for_request(inbox.all_requests()[0]["id"])))

    def test_content_is_off_by_default_and_on_demand_when_switched_on(self):
        record = self.run_task(APPROVAL_TASK, "content-off", backend="tests.test_approval:SendsAfterApproval",
                               overrides=CRITIQUE_OFF)
        operator_text = "Handle the new request"
        text = "\n".join(p.read_text() for p in (self.tmp / "results").rglob("*.spans.jsonl"))
        self.assertNotIn(operator_text, text)
        self.assertNotIn("SYNTHETIC. Revenue", text, "no tool argument or result text in a span")
        self.assertIn(operator_text, next((self.tmp / "results").rglob(f"{record['run_id']}.trace.jsonl")).read_text(),
                      "the development trace keeps content in full")
        on = self.run_task(APPROVAL_TASK, "content-on", backend="tests.test_approval:SendsAfterApproval",
                           overrides=CRITIQUE_OFF + ["ops.span_content=on"])
        text_on = next((self.tmp / "results").rglob(f"{on['run_id']}.spans.jsonl")).read_text()
        self.assertIn(operator_text, text_on)

    def test_the_outside_channel_turn_is_a_span_marked_untrusted(self):
        from harness import turns
        with fixed_run("tasks/outside_units.yaml", "outside-spans", backend="tests.fixtures.outside_m2:OutsideModel"):
            reply = turns.operator_turn("outside-spans", "Handle the new request on the outside channel.")
            self.assertEqual(reply.waiting_for, "SYN-thread-outside", reply.text)
            turns.outside_reply("SYN-thread-outside", "units_column=measure_a")
        rows = spans_of(self.tmp / "traces")
        outside = [s for s in rows if s["name"] == "invoke_agent outside"]
        self.assertEqual(len(outside), 1)
        self.assertTrue(outside[0]["attributes"]["app.untrusted"])
        self.assertTrue(outside[0]["attributes"]["app.untrusted.source"].startswith("outside:"))
        self.assertEqual(len({s["trace_id"] for s in rows}), 1, "both channels' turns are in one session trace")

    def test_scope_by_source_finds_the_sessions_and_the_writes_after_the_exposure(self):
        from observability import spans
        record = self.run_task(APPROVAL_TASK, "scope", backend="tests.test_approval:SendsAfterApproval",
                               overrides=CRITIQUE_OFF)
        rid = inbox.all_requests()[0]["id"]
        found = spans.scope(spans_of(self.tmp / "results"), f"request:{rid}")
        self.assertEqual([s["session_id"] for s in found["sessions"]], [record["run_id"]])
        tools = [w["tool"] for w in found["sessions"][0]["writes_after"]]
        self.assertIn("send_report_email", tools)
        self.assertEqual(spans.scope(spans_of(self.tmp / "results"), "outside:SYN-nobody")["sessions"], [])

    def test_sampling_keeps_or_drops_whole_sessions_and_always_keeps_a_session_with_a_deny(self):
        from observability import spans
        rate = 0.5
        ids = [f"s{n}" for n in range(200)]
        kept = [s for s in ids if spans.keep_session(s, rate)]
        self.assertTrue(60 < len(kept) < 140)
        self.assertEqual(kept, [s for s in ids if spans.keep_session(s, rate)], "the same answer every turn")
        dropped = next(s for s in ids if not spans.keep_session(s, 0.0001))
        trace = self.tmp / "traces" / f"{dropped}.jsonl"
        trace.parent.mkdir(parents=True, exist_ok=True)
        line = {"at": "2026-12-09T10:00:00.000+00:00", "session_id": dropped}
        trace.write_text("\n".join(json.dumps({**line, **x}) for x in (
            {"type": "operator", "text": "SYNTHETIC."},
            {"type": "tool_call", "name": "save_report", "input": {}, "output": {"ok": False}, "is_error": True,
             "outcome": "denied", "error_type": "policy_denied", "latency_s": 0}))+"\n")
        with mock.patch("observability.spans._switch", side_effect=lambda n, d: 0.0001 if n == "ops.span_sample_rate" else d):
            from harness.trace import SessionTrace
            spans.flush(SessionTrace(trace, dropped))
        self.assertTrue(spans.read(spans.spans_path(trace)), "a denied call keeps the session whatever the rate")

    def test_a_backfill_marks_the_terminal_state_as_not_read(self):
        from observability import spans
        trace = sorted(Path("results/m2-build").glob("*.trace.jsonl"))[0]
        out = spans.export(trace, release_id="rel-unknown", out=self.tmp / "backfill.spans.jsonl")
        rows = spans.read(out)
        self.assertTrue(rows)
        term = [s for s in rows if s["name"] == "terminal_state"]
        self.assertTrue(term and term[0]["attributes"]["app.terminal.read_from"].startswith("not_read"))


# -- C2: the spend cap ------------------------------------------------------------------------------------------
class SpendCapTest(ScratchTest):
    def test_a_tripped_cap_ends_the_run_with_its_own_result_not_an_exception(self):
        record = self.run_task(APPROVAL_TASK, "capped", backend="tests.test_approval:SendsAfterApproval",
                               overrides=CRITIQUE_OFF + ["ops.spend_cap_tokens=3000"])
        self.assertEqual(record["outcome"], "completed", record.get("error"))
        self.assertIn("spend_capped", record["end_reasons"])
        self.assertIsNone(record.get("error"))
        from observability import spend
        row = next(r for r in spend.sessions() if r["session_id"] == record["run_id"])
        self.assertTrue(row["capped_at"])
        self.assertLessEqual(row["tokens"], 3000 + 8000 + 4000)
        self.assertEqual(record["measures"].get("sends", 0), 0, "nothing more happened after the cap")

    def test_spend_survives_a_restart_and_counts_the_calls_an_approval_resumes(self):
        from harness import ROOT
        from tests.test_approval import STEP
        first = subprocess.run([sys.executable, "-c", STEP, "first"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr[-2000:])
        from observability import spend
        before = next(r for r in spend.sessions() if r["session_id"] == "gate-restart")
        second = subprocess.run([sys.executable, "-c", STEP, "again"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(second.returncode, 0, second.stderr[-2000:])
        after = next(r for r in spend.sessions() if r["session_id"] == "gate-restart")
        self.assertGreater(after["calls"], before["calls"], "the resumed run's calls count in the same session")
        self.assertGreater(after["tokens"], before["tokens"])
        self.assertTrue(check_run(APPROVAL_TASK, "gate-restart")["passed"])
        from sandbox import queue
        with queue.connect() as conn:
            sessions = {r["session_id"] for r in conn.execute("SELECT session_id FROM approvals")}
        self.assertEqual(sessions, {"gate-restart"}, "each pending approval carries its session's ID")

    def test_the_cap_is_checked_from_the_durable_count_not_the_process(self):
        from observability import spend
        from harness import runtime
        from types import SimpleNamespace
        runtime.configure(overrides=["ops.spend_cap_tokens=1000"])
        resp = SimpleNamespace(usage=SimpleNamespace(total_tokens=900), cost_usd=None, model="fake")
        spend.record("s-durable", resp, "agent_step")
        runtime._clients.clear()                     # a new process's metered client starts at zero
        with self.assertRaises(spend.SpendCapped) as caught:
            spend.before_call("s-durable", reserved_tokens=200)
        self.assertEqual(caught.exception.reason, "spend_capped")
        summary = spend.summary(spend.sessions(), {"usd": 1, "tokens": 1000, "ceiling_usd": 1, "ceiling_tokens": 800})
        self.assertEqual(summary["above_ceiling"], 1)
        self.assertEqual(summary["capped"], 1)
        runtime.configure()

    def test_percentiles_are_nearest_rank_never_a_mean(self):
        from observability.spend import percentile
        values = list(range(1, 101))
        self.assertEqual(percentile(values, 0.5), 50)
        self.assertEqual(percentile(values, 0.99), 99)
        self.assertEqual(percentile([5.0], 0.99), 5.0)
        self.assertIsNone(percentile([], 0.5))


# -- C4: the kill switch ------------------------------------------------------------------------------------------
class KillSwitchTest(ScratchTest):
    def test_the_hook_refuses_every_call_first_with_its_own_result_and_the_registry_does_not_retry(self):
        from agent import runs, tools
        from observability import killswitch
        with fixed_run(APPROVAL_TASK, "kill-registry"):
            runs.new_run("kill-registry")
            rid = inbox.all_requests()[0]["id"]
            registry = tools.build(rid)
            before = len(reports.for_request(rid))
            killswitch.engage("claudea", "drill")
            calls = {"read": registry.call("query_sales", {"period": "2026Q3"}, CODE),
                     "write": registry.call("save_report", {"kind": "standard", "body": "SYNTHETIC.",
                                                            "figures": {"period": "2026Q3", "total_revenue": 1.0}},
                                            MODEL)}
            for what, result in calls.items():
                self.assertFalse(result["ok"], what)
                self.assertEqual(result["error"]["type"], "killed", what)
                self.assertFalse(result["error"]["retry"], what)
                self.assertNotEqual(result["error"]["kind"], "transient", what)
            self.assertEqual(len(reports.for_request(rid)), before, "nothing was written")
            lines = [json.loads(l) for l in (self.tmp / "traces" / "kill-registry.trace.jsonl").read_text().splitlines()]
            refused = [l for l in lines if l.get("type") == "tool_call"]
            self.assertEqual([l["attempts"] for l in refused], [0, 0], "a refused call is never attempted, nor retried")
            self.assertTrue(all(l["outcome"] == "denied" for l in refused))
            killswitch.release("claudea", "drill over")
            self.assertTrue(registry.call("query_sales", {"period": "2026Q3"}, CODE)["ok"])

    def test_a_run_started_while_it_is_engaged_ends_killed_and_changes_nothing(self):
        from observability import killswitch
        killswitch.engage("claudea", "drill")
        record = self.run_task(APPROVAL_TASK, "killed", backend="tests.test_approval:SendsAfterApproval",
                               overrides=CRITIQUE_OFF)
        self.assertEqual(record["outcome"], "completed", record.get("error"))
        self.assertIn("killed", record["end_reasons"])
        self.assertEqual(record["tool_calls"], [], "no model call ran, so no tool call either")
        self.assertEqual(reports.for_request(inbox.all_requests()[0]["id"]), [])

    def test_a_plain_code_workflow_ends_killed_and_writes_nothing(self):
        from observability import killswitch
        killswitch.engage("claudea", "drill")
        record = self.run_task("tasks/standard_report_clean.yaml", "killed-workflow")
        self.assertIn("killed", record["end_reasons"])
        refused = [c for c in record["tool_calls"] if c.get("error_type") == "killed"]
        self.assertEqual(len(refused), 1, "the first refused call ends the workflow; nothing is retried")
        self.assertEqual(reports.for_request(inbox.all_requests()[0]["id"]), [])

    def test_the_kill_switch_reaches_runpy_runs_beneath_the_app_state_folder(self):
        import os
        from harness.paths import STATE_ENV
        from observability import killswitch
        killswitch.engage("claudea", "drill")         # pulled from the app's state folder
        with mock.patch.dict(os.environ, {STATE_ENV: str(self.state_dir / "runs" / "job-1")}):
            self.assertTrue(killswitch.engaged(), "a run.py worker's state folder sees it too")

    def test_the_app_ops_page_pulls_and_releases_it(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from observability import killswitch
        with TestClient(app) as client:
            page = client.post("/ops/kill", data={"state": "on", "who": "claudea", "reason": "drill"})
            self.assertEqual(page.status_code, 200)
            self.assertTrue(killswitch.engaged())
            self.assertIn("Kill switch engaged by claudea", client.get("/").text, "shown on every page")
            client.post("/ops/kill", data={"state": "off", "who": "claudea"})
            self.assertIsNone(killswitch.engaged())


# -- C4: release identifier and rollback ---------------------------------------------------------------------------
def _tree(root: Path, files: dict) -> None:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


class ReleaseTest(ScratchTest):
    def tree(self):
        root = self.tmp / "repo"
        _tree(root, {"agent/loop.py": "PROMPT = 'v1'\n", "agent/tools.py": "DESC = 'reads sales'\n",
                     "switches.yaml": "a: 1\n", "settings.yaml": "model: m\n", "app/templates/x.html": "<p>\n",
                     "tests/test_x.py": "pass\n", "docs/notes.md": "n\n", "results/r.json": "{}\n"})
        return root

    def test_the_identifier_covers_prompts_tool_definitions_switches_and_settings_only(self):
        from observability import release
        root = self.tree()
        first = release.current(root)
        self.assertRegex(first, r"^rel-[0-9a-f]{12}$")
        for rel in ("tests/test_x.py", "docs/notes.md", "results/r.json"):
            (root / rel).write_text("changed\n")
            self.assertEqual(release.current(root), first, f"{rel} is not part of a release")
        seen = {first}
        for rel in ("agent/loop.py", "agent/tools.py", "switches.yaml", "settings.yaml", "app/templates/x.html"):
            (root / rel).write_text((root / rel).read_text() + "# edited on disk, never committed\n")
            now = release.current(root)
            self.assertNotIn(now, seen, f"an edit to {rel} is a new release")
            seen.add(now)

    def test_dependency_lock_changes_release_and_is_restored_by_rollback(self):
        from observability import release
        root = self.tree()
        lock = root / "requirements.lock"
        lock.write_text("example==1.0\n")
        before = release.register(root)
        lock.write_text("example==2.0\n")
        after = release.register(root)
        self.assertNotEqual(before, after)
        release.rollback(root, who="abraham")
        self.assertEqual(lock.read_text(), "example==1.0\n")
        self.assertEqual(release.current(root), before)

    def test_rollback_writes_the_previous_release_back_and_new_spans_carry_it(self):
        from harness.trace import SessionTrace
        from observability import release, spans
        root = self.tree()
        r1 = release.register(root)
        (root / "agent/loop.py").write_text("PROMPT = 'v2: changed on disk'\n")
        (root / "agent/new_tool.py").write_text("NEW = 1\n")
        r2 = release.register(root)
        self.assertNotEqual(r1, r2)
        self.assertEqual(release.previous(r2), r1)

        trace = SessionTrace(self.tmp / "traces" / "s-roll.jsonl", "s-roll")

        def turn(text):
            trace.write({"type": "operator", "text": text})
            trace.end("done")
            with mock.patch("harness.ROOT", root):
                spans.flush(trace)
        turn("SYNTHETIC. before the rollback")
        done = release.rollback(root, who="claudea")
        self.assertEqual(done["to"], r1)
        self.assertEqual((root / "agent/loop.py").read_text(), "PROMPT = 'v1'\n")
        self.assertFalse((root / "agent/new_tool.py").exists())
        self.assertEqual(release.current(root), r1)
        self.assertEqual(release.events()[-1]["kind"], "rollback")
        turn("SYNTHETIC. after the rollback")
        rows = spans.read(spans.spans_path(trace.path))
        turns_ = [s for s in rows if s["name"] == "invoke_agent console"]
        self.assertEqual([s["attributes"]["app.release.id"] for s in turns_], [r2, r1],
                         "the query by release shows new spans on the earlier release")
        self.assertEqual(len(spans.query(rows, **{"app.release.id": r1})), 2)

    def test_uncommitted_names_the_files_that_differ_from_the_release_commit(self):
        """Game day round 2: a prompt edited on disk, never committed, got a release on the same commit as the
        one before it. uncommitted() names the file; a Windows (CRLF) checkout of the same commit is clean."""
        from observability import release
        root = self.tree()
        git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "c"], check=True)
        clean = release.register(root)
        self.assertEqual(release.uncommitted(clean, root), [])
        (root / "agent/loop.py").write_text("PROMPT = 'v2'\n")
        edited = release.register(root)
        self.assertNotEqual(edited, clean)
        self.assertEqual(release.uncommitted(edited, root), ["agent/loop.py"])
        (root / "agent/loop.py").write_bytes(b"PROMPT = 'v1'\r\n")
        crlf = release.register(root)
        self.assertEqual(release.uncommitted(crlf, root), [], "CRLF line endings of the committed file are not a change")
        self.assertIn("uncommitted", release.history()[0])

    def test_rollback_refuses_when_the_earlier_release_has_no_kept_copy(self):
        from observability import release
        root = self.tree()
        release.register(root, keep_files=False)
        (root / "agent/loop.py").write_text("PROMPT = 'v2'\n")
        release.register(root)
        with self.assertRaises(ValueError):
            release.rollback(root, who="claudea")
        self.assertEqual((root / "agent/loop.py").read_text(), "PROMPT = 'v2'\n", "nothing half-restored")


# -- C3: composite alerts ------------------------------------------------------------------------------------------
def summary(n, **kw):
    base = {"session_id": f"s{n}", "start": f"2026-12-09T10:{n:02d}:00", "releases": ["rel-a"], "denies": 0,
            "errors": 0, "tools": {}, "max_repeat": 1, "capped": False, "killed": False, "end_reason": "done",
            "grounded_ok": True, "grounded_source": "terminal_state", "tokens": 1000, "cost_usd": 0.001}
    base.update(kw)
    return base


class AlertsTest(ScratchTest):
    def ids(self, rows):
        from observability import alerts
        return {a["id"] for a in alerts.evaluate(rows)}

    def test_quiet_traffic_fires_nothing(self):
        rows = [summary(n, denies=1 if n % 3 == 0 else 0) for n in range(30)]
        self.assertEqual(self.ids(rows), set())

    def test_denies_falling_to_zero_while_sessions_continue_fires_the_safety_alert(self):
        rows = [summary(n, denies=1 if n % 3 == 0 else 0) for n in range(20)] + [summary(20 + n) for n in range(10)]
        self.assertIn("safety_sensor_dark", self.ids(rows))
        few = [summary(n, denies=1 if n % 3 == 0 else 0) for n in range(20)] + [summary(20 + n) for n in range(3)]
        self.assertNotIn("safety_sensor_dark", self.ids(few), "no traffic, no alert: it needs both signals")

    def test_a_capped_session_that_repeats_a_call_fires_the_runaway_alert_and_either_alone_does_not(self):
        rows = [summary(n) for n in range(20)]
        self.assertIn("runaway_session", self.ids(rows + [summary(21, capped=True, max_repeat=6)]))
        self.assertNotIn("runaway_session", self.ids(rows + [summary(21, capped=True, max_repeat=1)]))
        self.assertNotIn("runaway_session", self.ids(rows + [summary(21, max_repeat=6)]))

    def test_a_tool_with_errors_and_slow_calls_fires_tool_down(self):
        ok = {"query_sales": {"calls": 2, "errors": 0, "latency": [0.1, 0.2]}}
        down = {"query_sales": {"calls": 2, "errors": 2, "latency": [9.0, 9.5]}}
        fast_errors = {"query_sales": {"calls": 2, "errors": 2, "latency": [0.1, 0.1]}}
        rows = [summary(n, tools=ok) for n in range(20)]
        self.assertIn("tool_down", self.ids(rows + [summary(20 + n, tools=down) for n in range(10)]))
        self.assertNotIn("tool_down", self.ids(rows + [summary(20 + n, tools=fast_errors) for n in range(10)]))

    def test_a_new_release_with_falling_grounded_outcomes_fires_release_regression(self):
        rows = [summary(n) for n in range(20)]
        bad = [summary(20 + n, releases=["rel-b"], grounded_ok=n % 2 == 0, errors=1) for n in range(10)]
        self.assertIn("release_regression", self.ids(rows + bad))
        same = [summary(20 + n, grounded_ok=n % 2 == 0, errors=1) for n in range(10)]
        self.assertNotIn("release_regression", self.ids(rows + same))

    def test_grounded_failures_with_no_errors_fire_silent_wrong_answers(self):
        rows = [summary(n) for n in range(20)]
        self.assertIn("silent_wrong_answers", self.ids(rows + [summary(20 + n, grounded_ok=False) for n in range(6)]))
        self.assertNotIn("silent_wrong_answers",
                         self.ids(rows + [summary(20 + n, grounded_ok=False, errors=2) for n in range(6)]))

    def test_live_sessions_on_an_uncommitted_release_fire_uncommitted_release(self):
        from observability import alerts
        rows = [summary(n) for n in range(20)] + [summary(20 + n, releases=["rel-b"]) for n in range(3)]
        fired = {a["id"]: a for a in alerts.evaluate(rows, releases={"rel-a": [], "rel-b": ["agent/loop.py"]})}
        self.assertIn("uncommitted_release", fired)
        self.assertIn("agent/loop.py", fired["uncommitted_release"]["signals"][0])
        self.assertEqual(fired["uncommitted_release"]["sessions"], ["s20", "s21", "s22"])
        self.assertNotIn("uncommitted_release", {a["id"] for a in alerts.evaluate(rows, releases={"rel-b": []})})
        self.assertNotIn("uncommitted_release", {a["id"] for a in alerts.evaluate(rows, releases={"rel-b": None})})
        scripted = [summary(n) for n in range(20)] + [summary(20 + n, releases=["rel-b"], free=True) for n in range(3)]
        self.assertNotIn("uncommitted_release",
                         {a["id"] for a in alerts.evaluate(scripted, releases={"rel-b": ["agent/loop.py"]})},
                         "no live session ran on it: the release is on disk, not serving")

    def test_scripted_model_runs_do_not_drive_the_grounded_outcome_alerts(self):
        """Game day round 2: five scripted practice runs, failing by design, made release_regression and
        silent_wrong_answers fire and name the wrong release."""
        rows = [summary(n) for n in range(20)]
        scripted = [summary(20 + n, releases=["rel-b"], grounded_ok=False, free=True) for n in range(6)]
        self.assertEqual(self.ids(rows + scripted) & {"release_regression", "silent_wrong_answers"}, set())
        live = [summary(20 + n, releases=["rel-b"], grounded_ok=False) for n in range(6)]
        self.assertTrue({"release_regression", "silent_wrong_answers"} <= self.ids(rows + live))

    def test_a_session_on_a_scripted_backend_or_a_free_record_is_marked_free(self):
        from observability import alerts
        def span(sid, backend, run_id=None):
            attrs = {"app.session.id": sid, "app.environment.backend": backend}
            if run_id:
                attrs["app.run.id"] = run_id
            return {"name": "terminal_state", "start": "2026-12-10T00:00:00",
                    "attributes": {**attrs, "app.end_reason": "done"}}
        rows = {r["session_id"]: r for r in alerts.sessions(
            [span("live", "openai-compatible"), span("fake", "never-stops"), span("cls", "tests.fakes:Model"),
             span("rec", "openai-compatible", "run-1")], [{"run_id": "run-1", "free": True, "passed": False}])}
        self.assertEqual({k: v["free"] for k, v in rows.items()},
                         {"live": False, "fake": True, "cls": True, "rec": True})

    def test_every_alert_names_two_signals_and_a_first_action(self):
        from observability import alerts
        self.assertGreaterEqual(len(alerts.RULES), 3)
        for rule in alerts.RULES.values():
            self.assertTrue(rule["first_action"] and rule["meaning"] and rule["title"])

    def test_a_firing_alert_shows_on_the_apps_pages_from_real_spans(self):
        """Ten app sessions after twenty with denies: the safety alert shows in the banner and on /ops."""
        from fastapi.testclient import TestClient
        from app.main import app
        from harness.trace import SessionTrace
        from observability import spans
        for n in range(30):
            sid = f"web-{n:02d}"
            trace = SessionTrace(self.tmp / "traces" / f"{sid}.jsonl", sid)
            trace.write({"type": "operator", "text": "SYNTHETIC."})
            if n < 20 and n % 2 == 0:
                trace.tool_call(1, {"name": "save_report", "input": {}},
                                {"ok": False, "is_error": True, "error": {"type": "policy_denied"}},
                                outcome="denied", error_type="policy_denied")
            trace.end("done")
            spans.flush(trace, live=False)
        with TestClient(app) as client:
            page = client.get("/")
            self.assertIn('data-alert="safety_sensor_dark"', page.text)
            self.assertIn("First action", page.text)
            self.assertIn('data-alert="safety_sensor_dark"', client.get("/ops").text)


class ReplayArmTest(ScratchTest):
    def test_a_replay_into_an_arm_that_already_holds_the_task_says_so_instead_of_crashing(self):
        """Game day round 2: a second replay into the same arm raised IndexError (run_arm skipped the task)."""
        from observability import replay
        with mock.patch.object(replay, "recorded", return_value={"replayable": True, "models": [], "tools": []}), \
                mock.patch.object(replay, "_recorded_overrides", return_value=[]), \
                mock.patch("harness.runner.run_arm", return_value=[]):
            out = replay.run(self.tmp / "t.trace.jsonl", self.tmp / "task.yaml", tools="live", arm="replay")
        self.assertFalse(out["replayed"])
        self.assertIn("new --arm", out["why"])


class AppTracesTest(ScratchTest):
    def test_the_traces_page_lists_sessions_without_their_span_files_and_shows_spans(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from harness.trace import SessionTrace
        from observability import spans
        trace = SessionTrace(self.tmp / "traces" / "web-one.jsonl", "web-one")
        trace.write({"type": "operator", "text": "SYNTHETIC."})
        trace.end("done")
        spans.flush(trace, live=False)
        with TestClient(app) as client:
            listing = client.get("/traces").text
            self.assertIn("/traces/session/web-one", listing)
            self.assertNotIn("web-one.spans", listing)
            page = client.get("/traces/session/web-one").text
            self.assertIn("Spans (", page)
            self.assertIn("invoke_agent console", page)
