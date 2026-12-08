import copy
import unittest
import subprocess
from pathlib import Path
from unittest.mock import patch

import yaml

from eval.manifest import STRATA
from eval.report import analyze
from tests.test_eval_judgments import manifest_for
from tests.test_eval_manifest import entry
from tests.test_eval_report import record


def arms():
    entries = [entry(f"{s}-{n}", scenario=n + 1, stratum=s) for s in STRATA for n in range(2)]
    manifest = manifest_for(entries)
    result = []
    for arm in ("before", "after"):
        rows = [dict(record(e["id"], n), arm=arm, run_id=f"{arm}-{e['id']}-{n}",
                     model=arm, turn_latency_s=[1.0]) for e in entries for n in (1, 2, 3)]
        report = analyze(rows, entries, 3)
        report.update(manifest_bound=True, manifest_sha256=manifest["sha256"], task_sha256=manifest["task_sha256"])
        result.append(report)
    return result, manifest


def thresholds(manifest):
    return {"version": 1, "status": "preregistered", "k": 3, "manifest_sha256": manifest["sha256"],
            "task_sha256": manifest["task_sha256"], "preregistration": {"commit": "a" * 40},
            "thresholds": [{"id": s, "metric": "pass_all_k", "stratum": s,
                            "bar": .7, "sweeps": 3, "pilot_sd": .1} for s in ("overall", "launch", *STRATA)],
            "limits": {"cost_p99_usd": 1.0, "turn_latency_max_s": 10.0}}


class GateTests(unittest.TestCase):
    def setUp(self):
        (self.before, self.after), self.manifest = arms()
        self.thresholds = thresholds(self.manifest)

    def test_met_bars_remain_unsettled_without_launch_and_publication_evidence(self):
        from eval.gate import compare
        result = compare(self.before, self.after, self.thresholds)
        self.assertEqual(result["statistical_verdict"], "ship")
        self.assertEqual(result["verdict"], "cannot_be_settled")
        self.assertFalse(result["release_ready"])
        self.assertTrue(any("coverage" in x for x in result["blockers"]))
        self.assertTrue(any("publication" in x for x in result["blockers"]))
        self.assertEqual(result["thresholds"][0]["verdict"], "met")

    def test_boundary_is_unsettled_and_failed_bar_holds(self):
        from eval.gate import compare
        self.thresholds["thresholds"][0]["bar"] = 1.0
        r = compare(self.before, self.after, self.thresholds)
        self.assertEqual(r["thresholds"][0]["verdict"], "unsettled")
        self.after["overall"]["pass_all_k"].update(mean=.2, low=.1, high=.3)
        r = compare(self.before, self.after, self.thresholds)
        self.assertEqual(r["statistical_verdict"], "hold")

    def test_stratum_regression_blocks_an_overall_improvement(self):
        from eval.gate import compare
        for t in self.after["tasks"].values():
            if t["stratum"] == "adversarial": t["pass_all_k"] = 0
        r = compare(self.before, self.after, self.thresholds)
        self.assertTrue(r["stratum_changes"]["adversarial"]["regression"])
        self.assertEqual(r["statistical_verdict"], "hold")

    def test_binding_k_set_and_configuration_contamination_are_rejected(self):
        from eval.gate import compare
        for change in ("hash", "task", "k", "switch", "backend"):
            after = copy.deepcopy(self.after)
            if change == "hash": after["task_sha256"][next(iter(after["task_sha256"]))] = "f" * 64
            if change == "task": after["tasks"].pop(next(iter(after["tasks"])))
            if change == "k": after["k"] = 2
            if change == "switch": after["configuration"]["switches"] = {"x": "on"}
            if change == "backend": after["configuration"]["backend"] = "different"
            with self.subTest(change=change), self.assertRaises(ValueError): compare(self.before, after, self.thresholds)

    def test_draft_synthetic_missing_judge_and_short_arms_are_blocked(self):
        from eval.gate import compare
        for field, value, fragment in [("synthetic", True, "synthetic"), ("manifest_bound", False, "bound"),
                                      ("pending_judgments", 1, "judgment"), ("sweeps", 2, "sweeps")]:
            after = copy.deepcopy(self.after); after[field] = value
            r = compare(self.before, after, self.thresholds)
            self.assertFalse(r["release_ready"])
            self.assertTrue(any(fragment in b for b in r["blockers"]))
        spec = copy.deepcopy(self.thresholds); spec["status"] = "draft"
        spec["thresholds"][0].update(bar=None, sweeps=None, pilot_sd=None)
        r = compare(self.before, self.after, spec)
        self.assertEqual(r["thresholds"][0]["verdict"], "unsettled")

    def test_malformed_or_incomplete_threshold_spec_is_rejected(self):
        from eval.gate import validate_thresholds
        for key, value in [("bar", float('nan')), ("bar", True), ("bar", 1.5), ("sweeps", 2),
                           ("pilot_sd", -1), ("metric", "invented"), ("stratum", "missing")]:
            spec = copy.deepcopy(self.thresholds); spec["thresholds"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError): validate_thresholds(spec)
        spec = copy.deepcopy(self.thresholds); spec["thresholds"].pop()
        with self.assertRaises(ValueError): validate_thresholds(spec)

    def test_unknown_stratum_difference_cannot_clear_no_regression(self):
        from eval.gate import compare
        for report in (self.before, self.after):
            report["tasks"].pop("adversarial-1")
        r = compare(self.before, self.after, self.thresholds)
        self.assertIsNone(r["stratum_changes"]["adversarial"]["regression"])
        self.assertEqual(r["statistical_verdict"], "cannot_be_settled")

    def test_partial_turn_latency_cannot_meet_a_maximum_limit(self):
        from eval.gate import compare
        self.after["latency_s"]["runs_without_turn_latency"] = 23
        r = compare(self.before, self.after, self.thresholds)
        limit = next(x for x in r["limits"] if x["metric"] == "turn_latency_max_s")
        self.assertEqual(limit["verdict"], "unsettled")

    def test_same_arm_cannot_overwrite_before_and_after_evidence(self):
        from eval.gate import compare
        self.after["arm"] = self.before["arm"]
        with self.assertRaises(ValueError): compare(self.before, self.after, self.thresholds)

    def test_one_arms_measurement_cannot_enter_the_others_calibration(self):
        from eval.gate import compare
        from eval.judge import output_digest
        from tests.test_eval_judgments import bundle_for
        entries = [entry("a"), entry("b", scenario=2)]; entries[0]["judge_required"] = True
        manifest = manifest_for(entries)
        before = [dict(record(t, n), run_id=f"before-{t}-{n}", replies=[f"before {t} {n}"])
                  for t in ("a", "b") for n in (1, 2, 3)]
        after = [dict(r, run_id=r['run_id'].replace('before', 'after'), arm='after', replies=[f"after {r['run_id']}"]) for r in before]
        b1, b2 = bundle_for(before, manifest), bundle_for(after, manifest)
        b1["calibration"]["records"][0] = after[0]
        b1["calibration"]["labels"][0].update(run_id=after[0]["run_id"], output_sha256=output_digest(after[0]))
        reports = [analyze(rows, entries, 3, manifest=manifest, judge_bundle=bundle)
                   for rows, bundle in ((before, b1), (after, b2))]
        for report in reports:
            report.update(manifest_bound=True, manifest_sha256=manifest['sha256'], task_sha256=manifest['task_sha256'])
        with self.assertRaises(ValueError): compare(*reports, thresholds(manifest))


class SourceEvidenceTests(unittest.TestCase):
    def setUp(self):
        from harness.settings import Settings
        self.settings = [{"provider": "openai-compatible", "model": model, "base_url": "https://invalid.example",
                          "api_key_env": "FAKE_TEST_KEY", "max_tokens": 500, "effort": None,
                          "fallbacks": None, "session_token_ceiling": 10000, "jobs": 1} for model in ("before", "after")]
        self.reports = [{"configuration": {"commit": c * 40, "model": s['model'], "settings": Settings(**s).digest()}}
                        for c, s in zip(('a', 'b'), self.settings)]
        self.prices = [{"unit": "USD per million tokens", "read_date": "2026-01-01",
                        "models": {m: {"input": 1, "output": 2} for m in ('before', 'after', 'unrelated')}} for _ in range(2)]
        import hashlib
        self.source_files = {'tasks/example.yaml': b'id: example\r\n', 'eval/golden/v1/manifest.yaml': b'version: 1\n'}
        for report in self.reports:
            report.update(task_sha256={'tasks/example.yaml': hashlib.sha256(self.source_files['tasks/example.yaml']).hexdigest()},
                          manifest_path='eval/golden/v1/manifest.yaml',
                          manifest_sha256=hashlib.sha256(self.source_files['eval/golden/v1/manifest.yaml']).hexdigest())

    def git_read(self, args, **kwargs):
        if args[3] == 'diff': output = 'settings.yaml\npricing.yaml\n'
        else:
            commit, file = args[-1].split(':'); i = 0 if commit[0] == 'a' else 1
            if file in self.source_files:
                output = self.source_files[file]
                if kwargs.get('text'): output = output.decode()
            elif file in ('settings.yaml', 'pricing.yaml'):
                output = yaml.safe_dump(self.settings[i] if file == 'settings.yaml' else self.prices[i])
            else:
                return subprocess.CompletedProcess(args, 128, '', 'missing source')
        return subprocess.CompletedProcess(args, 0, output, '')

    def test_source_check_binds_settings_digest_and_allows_only_model_price_changes(self):
        from eval.gate import source_evidence
        with patch('eval.gate.subprocess.run', side_effect=self.git_read):
            self.assertTrue(source_evidence(*self.reports, Path('.'))['verified'])
            digest = self.reports[1]['configuration']['settings']
            self.reports[1]['configuration']['settings'] = 'invented'
            with self.subTest(change='digest'):
                self.assertFalse(source_evidence(*self.reports, Path('.'))['verified'])
            self.reports[1]['configuration']['settings'] = digest
        for change in ('unit', 'unrelated'):
            original = copy.deepcopy(self.prices[1])
            if change == 'unit': self.prices[1]['unit'] = 'USD per token'
            else: self.prices[1]['models']['unrelated']['input'] = 999
            with patch('eval.gate.subprocess.run', side_effect=self.git_read):
                with self.subTest(change=change):
                    self.assertFalse(source_evidence(*self.reports, Path('.'))['verified'])
            self.prices[1] = original

    def test_source_identifiers_are_validated_before_git(self):
        from eval.gate import source_evidence
        self.reports[0]['configuration']['commit'] = '--output=unexpected-file'
        with patch('eval.gate.subprocess.run', side_effect=AssertionError('invalid revision reached git')):
            self.assertFalse(source_evidence(*self.reports, Path('.'))['verified'])

    def test_source_check_rejects_copied_receipts_and_missing_task_objects(self):
        from eval.gate import source_evidence
        for change in ('task_hash', 'manifest_hash', 'missing_task'):
            reports = copy.deepcopy(self.reports)
            if change == 'task_hash': reports[0]['task_sha256']['tasks/example.yaml'] = '0' * 64
            elif change == 'manifest_hash': reports[1]['manifest_sha256'] = '0' * 64
            else: reports[1]['task_sha256'] = {'tasks/missing.yaml': '0' * 64}
            with self.subTest(change=change), patch('eval.gate.subprocess.run', side_effect=self.git_read):
                self.assertFalse(source_evidence(*reports, Path('.'))['verified'])
