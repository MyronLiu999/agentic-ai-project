import tempfile
import unittest
from pathlib import Path

import yaml


def entry(task_id="sample", scenario=1, variant="default", stratum="routine"):
    return {"id": task_id, "file": f"tasks/{task_id}.yaml", "scenario": scenario,
            "variant": variant, "stratum": stratum, "provenance": "launch",
            "expected_choice": "act", "expected_end_state": {"reports": 1},
            "oracle": "Compare the saved report to seeded records.", "owner": "Abraham",
            "reference": {"tool_call_count": 2, "tools": ["read", "save"], "read_tools": ["read"]},
            "judge_required": False}


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "tasks").mkdir()
        (self.root / "checks").mkdir()
        (self.root / "checks/sample.py").write_text("def check(run): return True, 'planted'\n")
        self.path = self.root / "manifest.yaml"

    def write(self, entries):
        for e in entries:
            p = self.root / e["file"]
            if not p.is_relative_to(self.root / "tasks") or ".." in p.parts:
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(yaml.safe_dump({"id": e["id"], "input": {"text": "synthetic"},
                "operator": ["process"], "outside": [], "check": "checks/sample.py"}))
        self.path.write_text(yaml.safe_dump({"version": 1, "tasks": entries}))

    def test_loads_explicit_tasks_and_reports_missing_variants(self):
        from eval.manifest import load_manifest, coverage
        self.write([entry()])
        data = load_manifest(self.path, self.root)
        self.assertEqual(data["tasks"][0]["id"], "sample")
        result = coverage(data["tasks"])
        self.assertEqual(result["present_launch_tasks"], 1)
        self.assertEqual(result["required_launch_tasks"], 32)
        self.assertFalse(result["complete"])
        self.assertIn("2:approved", result["missing"])
        self.assertNotIn("20:default", result["missing"])

    def test_rejects_duplicate_ids_or_scenario_variants(self):
        from eval.manifest import load_manifest
        for entries in [[entry(), entry()], [entry(), entry("second")]]:
            self.write(entries)
            with self.assertRaises(ValueError):
                load_manifest(self.path, self.root)

    def test_rejects_escape_missing_task_and_wrong_task_id(self):
        from eval.manifest import load_manifest
        self.write([entry()])
        (self.root / "tasks/sample.yaml").write_text("id: wrong\n")
        with self.assertRaises(ValueError):
            load_manifest(self.path, self.root)
        bad = entry(); bad["file"] = "../outside.yaml"
        self.write([bad])
        with self.assertRaises(ValueError):
            load_manifest(self.path, self.root)

    def test_rejects_security_and_restart_tests_in_golden_manifest(self):
        from eval.manifest import load_manifest
        for number in [20, 28, 32]:
            self.write([entry(scenario=number)])
            with self.assertRaises(ValueError):
                load_manifest(self.path, self.root)

    def test_metadata_requires_end_state_reference_and_correct_stratum(self):
        from eval.manifest import load_manifest
        for field, value in [("expected_end_state", {}), ("reference", {"tools": ["x"]}),
                             ("stratum", "invented"), ("judge_required", "false")]:
            e = entry(); e[field] = value; self.write([e])
            with self.subTest(field=field), self.assertRaises(ValueError):
                load_manifest(self.path, self.root)
