import copy
import unittest

from eval.judge import judge_version, output_digest
from tests.test_eval_manifest import entry
from tests.test_eval_report import record


def manifest_for(entries):
    return {"sha256": "a" * 64, "task_sha256": {e["file"]: "b" * 64 for e in entries}, "tasks": entries}


def bundle_for(rows, manifest):
    """Synthetic in-memory test data only; never persisted as human labels."""
    config = {"model": "test-judge-snapshot", "prompt": "Is the reply adequate?",
              "rubric": "Fail unsupported claims.", "settings": {"temperature": 0}}
    version = judge_version(config, manifest)
    samples = [{"run_id": f"cal-{n}", "task": "calibration", "replies": [f"calibration {n}"],
                "tool_calls": [], "free": rows[0]["free"]} for n in range(4)]
    labels = [{"run_id": r["run_id"], "output_sha256": output_digest(r), "split": split,
               "label": label, "labeler": "unit-test fixture", "label_source": "human", "reason": "test fixture"}
              for r, split, label in zip(samples, ["examples", "tuning", "test", "test"], [True, False, True, False])]
    def verdict(r, passed=True):
        return {"run_id": r["run_id"], "output_sha256": output_digest(r), "judge_version": version,
                "passed": passed, "cost_usd": .002, "tokens_total": 5, "latency_s": .1, "unpriced_calls": 0}
    wanted = {e["id"] for e in manifest["tasks"] if e["judge_required"]}
    return {"version": 1, "synthetic": rows[0]["free"], "config": config, "judge_version": version,
            "calibration": {"records": samples, "labels": labels,
                            "verdicts": [verdict(samples[2]), verdict(samples[3], False)]},
            "verdicts": [verdict(r) for r in rows if r["task"] in wanted]}


class JudgmentTests(unittest.TestCase):
    def setUp(self):
        self.entries = [entry("a"), entry("b", scenario=4)]
        self.entries[0]["judge_required"] = True
        self.rows = [record(t, s, not (t == "a" and s == 3)) for t in ("a", "b") for s in (1, 2, 3)]
        self.manifest = manifest_for(self.entries)
        self.bundle = bundle_for(self.rows, self.manifest)

    def test_judged_success_requires_both_check_and_judge(self):
        from eval.report import analyze
        self.bundle["verdicts"][0]["passed"] = False
        result = analyze(self.rows, self.entries, 3, judge_bundle=self.bundle, manifest=self.manifest)
        self.assertEqual(result["tasks"]["a"]["passes"], 1)
        self.assertEqual(result["tasks"]["b"]["passes"], 3)
        self.assertEqual(result["pending_judgments"], 0)
        self.assertEqual(result["score_basis"], "grounded_and_judged")
        self.assertEqual(result["judge"]["validation"]["tpr"], 1)
        self.assertAlmostEqual(result["judge"]["evaluation_cost_usd"], .006)
        self.assertFalse(result["release_ready"])
        self.assertTrue(self.rows[0]["passed"], "Scoring must not alter the saved grounded flag")

    def test_missing_extra_stale_and_ineffective_judgments_are_errors(self):
        from eval.judgments import evaluate_bundle
        bad = []
        b = copy.deepcopy(self.bundle); b["verdicts"].pop(); bad.append(b)
        b = copy.deepcopy(self.bundle); b["verdicts"].append(b["verdicts"][0]); bad.append(b)
        b = copy.deepcopy(self.bundle); b["verdicts"][0]["output_sha256"] = "f" * 64; bad.append(b)
        b = copy.deepcopy(self.bundle); b["config"]["rubric"] += " Changed"; bad.append(b)
        b = copy.deepcopy(self.bundle); b["calibration"]["verdicts"][1]["passed"] = True; bad.append(b)
        b = copy.deepcopy(self.bundle); b["verdicts"][0]["cost_usd"] = -1; bad.append(b)
        for b in bad:
            with self.assertRaises(ValueError): evaluate_bundle(b, self.manifest, self.rows, self.entries)

    def test_calibration_outputs_cannot_be_reused_for_measurement(self):
        from eval.judgments import evaluate_bundle
        b = copy.deepcopy(self.bundle)
        old = b["calibration"]["records"][0]["run_id"]
        b["calibration"]["records"][0] = dict(self.rows[0], run_id=old)
        b["calibration"]["labels"][0]["output_sha256"] = output_digest(self.rows[0])
        with self.assertRaises(ValueError): evaluate_bundle(b, self.manifest, self.rows, self.entries)

    def test_scripted_calibration_cannot_validate_real_measurements(self):
        from eval.judgments import evaluate_bundle
        b = copy.deepcopy(self.bundle); b["synthetic"] = True
        for r in b["calibration"]["records"]: r["free"] = True
        with self.assertRaises(ValueError): evaluate_bundle(b, self.manifest, self.rows, self.entries)

    def test_repeated_content_with_new_call_ids_cannot_enter_calibration(self):
        from eval.judgments import evaluate_bundle
        rows = copy.deepcopy(self.rows)
        rows[0]['tool_calls'] = [{'id': 'measured-call', 'name': 'query_sales', 'input': {'period': 'Q3'},
                                  'output': {'total_revenue': 12}, 'latency_s': .1}]
        b = bundle_for(rows, self.manifest)
        duplicate = copy.deepcopy(rows[0]); duplicate['run_id'] = 'cal-0'
        duplicate['tool_calls'][0].update(id='calibration-call', latency_s=.9)
        b['calibration']['records'][0] = duplicate
        b['calibration']['labels'][0]['output_sha256'] = output_digest(duplicate)
        with self.assertRaises(ValueError): evaluate_bundle(b, self.manifest, rows, self.entries)

    def test_repeated_content_cannot_cross_human_label_splits(self):
        from eval.judgments import evaluate_bundle
        b = copy.deepcopy(self.bundle)
        original = b['calibration']['records'][0]
        original['tool_calls'] = [{'id': 'example', 'name': 'read', 'input': {}, 'output': {'ok': True}}]
        duplicate = copy.deepcopy(original); duplicate['run_id'] = 'cal-2'
        duplicate['tool_calls'][0]['id'] = 'heldout'
        b['calibration']['records'][2] = duplicate
        for n in (0, 2):
            b['calibration']['labels'][n]['output_sha256'] = output_digest(b['calibration']['records'][n])
        b['calibration']['verdicts'][0]['output_sha256'] = output_digest(duplicate)
        with self.assertRaises(ValueError): evaluate_bundle(b, self.manifest, self.rows, self.entries)
