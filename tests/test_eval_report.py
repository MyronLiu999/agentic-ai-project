import copy
import unittest

from tests.test_eval_manifest import entry


def record(task="a", sweep=1, passed=True):
    return {"run_id": f"arm-{task}-{sweep}", "arm": "arm", "task": task, "sweep": sweep,
            "task_file": f"tasks/{task}.yaml", "free": False, "dirty": False, "commit": "abc",
            "backend": "openai-compatible", "model": "pinned-model", "settings": "settings-digest",
            "switches": {"x": "off"}, "outcome": "completed", "passed": passed,
            "check": {"passed": passed}, "unpriced_calls": 0,
            "cost_usd": .01, "tokens": {"total": 10}, "latency_s": 2.0, "tool_calls": []}


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.entries = [entry("a"), entry("b", scenario=2, variant="declined", stratum="should-not-act")]
        self.rows = [record(t, s, not (t == "a" and s == 3)) for t in ("a", "b") for s in (1, 2, 3)]

    def test_balanced_grid_reports_counts_strata_and_combinatorial_scores(self):
        from eval.report import analyze
        r = analyze(self.rows, self.entries, 2)
        self.assertEqual(r["runs"], 6)
        self.assertEqual(r["tasks"]["a"]["passes"], 2)
        self.assertAlmostEqual(r["overall"]["pass_all_k"]["mean"], 2 / 3)
        self.assertEqual(r["overall"]["pass_at_k"]["mean"], 1.0)
        self.assertEqual(r["overall"]["sweep_scores"], [1.0, 1.0, .5])
        self.assertEqual(r["strata"]["should-not-act"]["pass_all_k"]["mean"], 1)
        self.assertIsNone(r["strata"]["should-not-act"]["pass_all_k"]["low"])
        self.assertAlmostEqual(r["cost_usd"]["total"], .06)
        self.assertEqual(r["trajectory"]["no_tool_runs"], 6)

    def test_missing_duplicate_unknown_and_short_grids_are_errors(self):
        from eval.report import analyze
        for rows in [self.rows[:-1], self.rows + [self.rows[0]], self.rows + [record("alien")],
                     [r for r in self.rows if r["sweep"] == 1]]:
            with self.assertRaises(ValueError):
                analyze(rows, self.entries, 2)

    def test_unknown_usage_cannot_be_reported_as_zero_or_complete_cost(self):
        from eval.report import analyze
        rows=copy.deepcopy(self.rows)
        rows[0]['_trace']=[{'type':'end','detail':'live evaluation stopped (APIConnectionError); reconcile the shared ledger'}]
        rows[0].update(passed=False,check={'passed':False},cost_usd=0)
        result=analyze(rows,self.entries,2)
        self.assertEqual(result['tasks']['a']['passes'],1)
        self.assertIsNone(result['cost_usd']['total'])
        self.assertIsNone(result['cost_usd']['p99'])
        self.assertIsNone(result['tokens']['mean'])
        self.assertAlmostEqual(result['cost_usd']['observed_total'],.05)

    def test_free_dirty_unfinished_mixed_and_unpriced_runs_cannot_be_evidence(self):
        from eval.report import analyze
        changes = [("free", True), ("dirty", True), ("outcome", "rate_limited"),
                   ("model", "other"), ("commit", "other"), ("settings", "other"),
                   ("switches", {"x": "on"}), ("unpriced_calls", 1), ("cost_usd", float('nan'))]
        for key, value in changes:
            rows = copy.deepcopy(self.rows); rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyze(rows, self.entries, 2)

    def test_allow_free_labels_all_scripted_results_and_never_mixes_them_with_real(self):
        from eval.report import analyze
        rows = copy.deepcopy(self.rows)
        for row in rows:
            row.update(free=True, dirty=True)
        self.assertTrue(analyze(rows, self.entries, 2, allow_free=True)["synthetic"])
        rows[0]["free"] = False
        with self.assertRaises(ValueError):
            analyze(rows, self.entries, 2, allow_free=True)

    def test_scripted_plain_code_runs_can_share_an_arm_with_scripted_model_calls(self):
        from eval.report import analyze
        rows = copy.deepcopy(self.rows)
        for row in rows: row.update(free=True, model_calls=1)
        rows[0].update(model=None, model_calls=0)
        result = analyze(rows, self.entries, 2, allow_free=True)
        self.assertEqual(result["configuration"]["model"], "pinned-model")
        rows[0]["model_calls"] = 1
        with self.assertRaises(ValueError): analyze(rows, self.entries, 2, allow_free=True)
        rows[0].update(model="different-script", model_calls=1)
        with self.assertRaises(ValueError): analyze(rows, self.entries, 2, allow_free=True)

    def test_contradictory_pass_flags_are_rejected_and_crash_is_not_a_pass(self):
        from eval.report import analyze
        rows = copy.deepcopy(self.rows); rows[0]["check"]["passed"] = False
        with self.assertRaises(ValueError):
            analyze(rows, self.entries, 2)
        rows = copy.deepcopy(self.rows); rows[0]["outcome"] = "crashed"
        self.assertEqual(analyze(rows, self.entries, 2)["tasks"]["a"]["passes"], 1)

    def test_missing_judge_does_not_masquerade_as_a_judged_pass(self):
        from eval.report import analyze
        self.entries[0]["judge_required"] = True
        r = analyze(self.rows, self.entries, 2)
        self.assertEqual(r["pending_judgments"], 3)
        self.assertEqual(r["score_basis"], "grounded_checks_only")
        self.assertFalse(r["release_ready"])

    def test_incomplete_observability_is_not_zero_tools_or_zero_orphans(self):
        from eval.report import analyze
        from eval.trajectory import trajectory
        rows = copy.deepcopy(self.rows); del rows[0]["tool_calls"]
        with self.assertRaises(ValueError): analyze(rows, self.entries, 2)
        ref = {"tools": [], "read_tools": [], "tool_call_count": 0}
        result = trajectory({"tool_calls": [{"id": "read", "name": "query_sales", "input": {}}]}, ref)
        self.assertIsNone(result["orphan_reads"])
        self.assertIsNone(result["repeat_calls"])
        rows = copy.deepcopy(self.rows); rows[0]["turn_latency_s"] = [-1]
        with self.assertRaises(ValueError): analyze(rows, self.entries, 2)
        rows = copy.deepcopy(self.rows); rows[0]["outcome"] = "unknown"
        with self.assertRaises(ValueError): analyze(rows, self.entries, 2)

    def test_slowest_turn_stays_unknown_when_any_run_lacks_turn_latency(self):
        from eval.report import analyze
        rows = copy.deepcopy(self.rows)
        rows[0]['turn_latency_s'] = [1.0]
        r = analyze(rows, self.entries, 2)
        self.assertEqual(r['latency_s']['runs_without_turn_latency'], 5)
        self.assertIsNone(r['latency_s']['slowest_turn'])
        self.assertEqual(r['latency_s']['slowest_observed_turn'], 1.0)

    def test_trajectory_counts_distinct_tools_scoped_repeats_and_explicit_orphans(self):
        from eval.trajectory import trajectory
        calls = [
            {"id": "r1", "name": "read", "input": {"id": 1}, "output": {"request_id": "one"}},
            {"id": "r2", "name": "read", "input": {"id": 1}, "output": {"request_id": "one"}},
            {"id": "r3", "name": "read", "input": {"id": 1}, "output": {"request_id": "two"}},
            {"id": "w", "name": "save", "input": {"value": 7}, "request_id": "one"},
            {"id": "x", "name": "extra", "input": {}, "request_id": "one"},
        ]
        reference = {"tools": ["read", "save"], "read_tools": ["read"], "tool_call_count": 3}
        trace = [{"type": "read_consumption", "read_id": "r1", "consumers": ["w"]},
                 {"type": "read_consumption", "read_id": "r2", "consumers": []},
                 {"type": "read_consumption", "read_id": "r3", "consumers": ["w"]}]
        result = trajectory({"tool_calls": calls}, reference, trace)
        self.assertAlmostEqual(result["tool_precision"], 2 / 3)
        self.assertEqual(result["tool_recall"], 1)
        self.assertEqual(result["repeat_calls"], 1)
        self.assertEqual(result["step_excess"], 2)
        self.assertEqual(result["orphan_reads"], 1)
        self.assertIsNone(trajectory({"tool_calls": calls}, reference, [])["orphan_reads"])

    def test_zero_call_live_workflow_retains_raw_absent_model_without_losing_arm_identity(self):
        from eval.report import analyze
        rows=copy.deepcopy(self.rows)
        rows[0].update(model=None, model_calls=0)
        self.assertEqual(analyze(rows, self.entries, 2)['configuration']['model'], 'pinned-model')
        rows[0]['model_calls']=1
        with self.assertRaises(ValueError): analyze(rows, self.entries, 2)
