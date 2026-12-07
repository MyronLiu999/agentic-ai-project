import contextlib
import io
import json

from tests.support import ScratchTest


class EvaluationCommandTests(ScratchTest):
    def test_sizing_requires_an_eligible_pilot(self):
        from eval.__main__ import main
        pilot = {"synthetic": False, "k": 3, "overall": {"tasks": 5, "sweep_scores": [.6, .8, .4]},
                 "strata": {"should-not-act": {"tasks": 1}}, "cost_usd": {"mean": .01},
                 "coverage": {"present_launch_tasks": 1}}
        path = self.tmp / "pilot.json"
        command = ["size", "--pilot-report", str(path), "--target-tasks", "32", "--delta", ".1"]
        for bad in [dict(pilot, overall={"tasks": 1, "sweep_scores": [0, 1, 0]}),
                    dict(pilot, strata={}), dict(pilot, k=1), dict(pilot, coverage={"present_launch_tasks": 0})]:
            path.write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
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
        self.assertEqual(data["present_launch_tasks"], 11)
        self.assertEqual(len(data["missing"]), 21)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["validate", "--require-complete"]), 2)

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
