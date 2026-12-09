import contextlib
import io
import json

from tests.support import ScratchTest


class EvaluationCommandTests(ScratchTest):
    def test_receipt_synthetic_flag_must_match_records_and_real_receipts_are_supported(self):
        from eval.__main__ import report_arm, _binding
        from tests.test_eval_manifest import entry
        from tests.test_eval_judgments import manifest_for
        from tests.test_eval_report import record
        manifest = manifest_for([entry("a")]); folder = self.tmp / "saved-arm"; folder.mkdir()
        for n in (1, 2, 3):
            (folder / f"run-{n}.json").write_text(json.dumps(record("a", n)))
        receipt = _binding(manifest, manifest["tasks"], 3)
        (folder / "evaluation.json").write_text(json.dumps(receipt))
        with self.assertRaises(ValueError): report_arm(folder, manifest, 3)
        receipt["synthetic"] = False
        (folder / "evaluation.json").write_text(json.dumps(receipt))
        result = report_arm(folder, manifest, 3)
        self.assertTrue(result["manifest_bound"])
        self.assertFalse(result["synthetic"])

    def test_sizing_requires_an_eligible_pilot(self):
        from eval.__main__ import main
        pilot = {"synthetic": False, "k": 3, "manifest_bound": True, "score_basis": "grounded_checks_only",
                 "overall": {"tasks": 5, "sweep_scores": [.6, .8, .4]},
                 "strata": {"should-not-act": {"tasks": 1}}, "cost_usd": {"mean": .01},
                 "coverage": {"present_launch_tasks": 1}}
        path = self.tmp / "pilot.json"
        command = ["size", "--pilot-report", str(path), "--target-tasks", "32", "--delta", ".1"]
        for bad in [dict(pilot, overall={"tasks": 1, "sweep_scores": [0, 1, 0]}),
                    dict(pilot, strata={}), dict(pilot, k=1), dict(pilot, coverage={"present_launch_tasks": 0}),
                    dict(pilot, manifest_bound=False), dict(pilot, score_basis="grounded_and_judged"),
                    dict(pilot, score_basis=None)]:
            path.write_text(json.dumps(bad))
            with self.subTest(pilot=bad), contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(command), 2)
        path.write_text(json.dumps(pilot))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(command), 0)

    def test_manifest_validation_exposes_missing_team_coverage(self):
        from eval.__main__ import main
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["validate"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["present_launch_tasks"], 32)        # all three members' variants are in the manifest
        self.assertEqual(data["missing"], [])
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["validate", "--require-complete"]), 0)
        # A manifest without one member's variants still names them as missing and fails --require-complete.
        import tempfile, yaml
        from pathlib import Path
        from harness import ROOT
        full = yaml.safe_load((ROOT / "eval/golden/v1/manifest.yaml").read_text(encoding="utf-8"))
        part = {**full, "tasks": [t for t in full["tasks"] if t.get("owner") != "Claudea"]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.yaml"
            path.write_text(yaml.safe_dump(part), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["validate", "--manifest", str(path), "--root", str(ROOT)]), 0)
            data = json.loads(out.getvalue())
            self.assertEqual(data["present_launch_tasks"], 20)
            self.assertEqual(len(data["missing"]), 12)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["validate", "--manifest", str(path), "--root", str(ROOT),
                                       "--require-complete"]), 2)

    def test_scripted_sweep_uses_existing_runner_and_binds_manifest(self):
        from eval.__main__ import main
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["run", "--arm", "cli-test", "--sweeps", "1", "--k", "1",
                         "--task-id", "launch_04_workflow"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out.getvalue())["synthetic"])
        folder = self.tmp / "results/_free/cli-test"
        meta = json.loads((folder / "evaluation.json").read_text())
        self.assertTrue(meta["synthetic"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["report", str(folder), "--k", "1", "--allow-free"])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertTrue(data["manifest_bound"])
        self.assertEqual(data["tasks"]["launch_04_workflow"]["passes"], 1)

    def test_offline_runner_rejects_real_backend_before_any_call(self):
        from eval.__main__ import main
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["run", "--arm", "must-not-run", "--backend", "openai-compatible"]), 2)
        self.assertFalse((self.tmp / "results/must-not-run").exists())

    def test_gate_recomputes_scripted_arms_and_cannot_ship(self):
        from eval.__main__ import main
        import yaml
        from eval.manifest import STRATA
        spec = {"version": 1, "status": "draft", "k": 3,
                "thresholds": [{"id": s, "stratum": s, "metric": "pass_all_k", "bar": None,
                                "sweeps": None, "pilot_sd": None} for s in ("overall", "launch", *STRATA)]}
        path = self.tmp / "thresholds.yaml"; path.write_text(yaml.safe_dump(spec))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            for arm in ("before", "after"):
                self.assertEqual(main(["run", "--arm", arm, "--task-id", "launch_04_workflow"]), 0)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["gate", str(self.tmp / "results/_free/before"),
                                  str(self.tmp / "results/_free/after"), "--thresholds", str(path), "--allow-free"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["verdict"], "cannot_be_settled")
        self.assertTrue(any("synthetic" in b for b in data["blockers"]))

    def test_saved_judge_bundle_can_be_validated_without_a_model_call(self):
        from eval.__main__ import main
        from eval.manifest import load_manifest
        from eval.report import read_arm
        from tests.test_eval_judgments import bundle_for
        from harness import ROOT
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["run", "--arm", "judge-cli", "--task-id", "launch_04_workflow"]), 0)
        folder = self.tmp / "results/_free/judge-cli"
        manifest = load_manifest(ROOT / "eval/golden/v1/manifest.yaml")
        bundle = bundle_for(read_arm(folder), manifest)
        path = self.tmp / "judge.json"; path.write_text(json.dumps(bundle))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["judge-validate", str(folder), "--judgments", str(path), "--allow-free"]), 0)
        self.assertEqual(json.loads(out.getvalue())["validation"]["tpr"], 1)
