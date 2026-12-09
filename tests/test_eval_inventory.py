import json
import tempfile
import unittest
from pathlib import Path


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def put(self, arm, run_id, passed=False, free=False, trace=None):
        path = self.root / "results" / arm / f"{run_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"run_id": run_id, "arm": arm, "task": "sample", "passed": passed,
                                   "outcome": "completed", "free": free, "check": {"reason": "wrong state"}}))
        if trace is not None:
            path.with_suffix('.trace.jsonl').write_text('\n'.join(json.dumps(e) for e in trace))

    def test_counts_exclusions_and_locates_observed_success_before_failure(self):
        from eval.inventory import inventory
        self.put("arm", "failed", trace=[{"type": "tool_call", "name": "read", "output": {"ok": True}},
                                         {"type": "tool_call", "name": "write", "output": {"ok": False}},
                                         {"type": "tool_call", "name": "later", "output": {"ok": True}}])
        self.put("arm", "passed", passed=True, trace=[{"type": "run_end", "outcome": "completed", "passed": True}])
        self.put("_free/fake", "fake", free=True)
        self.put("discarded/old", "old")
        r = inventory(self.root)
        self.assertEqual((r["included_records"], r["passed_records"], r["failed_records"]), (2, 1, 1))
        self.assertEqual(r["excluded"], {"synthetic": 1, "discarded": 1})
        failed = r["failures"][0]
        self.assertEqual(failed["first_failure"]["line"], 2)
        self.assertEqual(failed["last_observed_success"]["line"], 1)
        self.assertIsNone(failed["first_wrong_step"])
        self.assertIsNone(failed["last_good_step"])
        self.assertEqual(failed["record"], "results/arm/failed.json")

    def test_missing_trace_and_duplicate_run_ids_are_reported(self):
        from eval.inventory import inventory
        self.put("one", "duplicate")
        self.put("two", "duplicate")
        r = inventory(self.root)
        self.assertTrue(r["issues"])
        self.assertEqual(r["failures_with_trace_issues"], 2)
        self.assertTrue(all(f["last_observed_success"] is None for f in r["failures"]))

    def test_legacy_check_pass_is_counted_as_passed(self):
        from eval.inventory import inventory
        self.put("arm", "legacy", passed=True, trace=[])
        path = self.root / "results/arm/legacy.json"
        record = json.loads(path.read_text())
        record.pop("passed")
        record["check"] = {"passed": True}
        path.write_text(json.dumps(record))
        result = inventory(self.root)
        self.assertEqual(result["passed_records"], 1)
        self.assertEqual(result["failed_records"], 0)

    def test_unreadable_trace_is_reported_without_losing_other_records(self):
        from eval.inventory import inventory
        self.put("arm", "bad", trace=[])
        (self.root / "results/arm/bad.trace.jsonl").write_bytes(b'\xff')
        self.put("arm", "good", passed=True, trace=[])
        result = inventory(self.root)
        self.assertEqual(result["included_records"], 2)
        self.assertEqual(result["passed_records"], 1)
        self.assertTrue(any("bad" in issue for issue in result["issues"]))
        self.assertEqual(result["failures_with_trace_issues"], 1)

    def test_success_locator_counts_physical_lines_with_unicode_text(self):
        from eval.inventory import inventory
        self.put("arm", "unicode", trace=[])
        trace = self.root / "results/arm/unicode.trace.jsonl"
        events = [{"type": "tool_call", "name": "read", "output": {"ok": True, "text": "a\u2028b"}},
                  {"type": "tool_call", "name": "write", "output": {"ok": False}}]
        trace.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events))
        result = inventory(self.root)
        failure = result["failures"][0]
        self.assertEqual(failure["first_failure"]["line"], 2)
        self.assertEqual(failure["last_observed_success"]["line"], 1)
        self.assertEqual(result["issues"], [])

    def test_missing_root_is_rejected(self):
        from eval.inventory import inventory
        with self.assertRaises(ValueError):
            inventory(self.root / "does-not-exist")

    def test_task_inventory_includes_both_supported_yaml_extensions(self):
        from eval.inventory import inventory
        tasks = self.root / "tasks"
        tasks.mkdir()
        (tasks / "one.yaml").write_text("id: one\nuse_case: report\n")
        (tasks / "two.yml").write_text("id: two\nuse_case: status\n")
        self.assertEqual({task["id"] for task in inventory(self.root)["task_files"]}, {"one", "two"})
