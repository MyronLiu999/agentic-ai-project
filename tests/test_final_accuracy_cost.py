import json
from pathlib import Path
import tempfile
import unittest

from experiments.analysis import final_accuracy_cost as plot


class SavedReportPlotTest(unittest.TestCase):
    def report(self, folder, **changes):
        value = {"arm": "saved", "runs": 72, "sweeps": 2, "synthetic": False,
                 "manifest_bound": True, "score_basis": "grounded_checks_only",
                 "configuration": {"commit": "abc"}, "tasks": {"x": {"passes": 1}},
                 "overall": {"tasks": 36, "pass_all_k": {"mean": .5, "low": .2, "high": .8}},
                 "cost_usd": {"total": None, "mean": None, "observed_total": .72},
                 "pending_judgments": 52}
        value.update(changes)
        path = Path(folder) / "report.json"
        path.write_text(json.dumps(value))
        return path

    def test_unknown_cost_stays_unknown_while_plot_uses_observed_subtotal(self):
        with tempfile.TemporaryDirectory() as folder:
            row = plot.summarize_report(self.report(folder), "grounded_checks_only")
        self.assertIsNone(row["cost_usd_mean"])
        self.assertEqual(row["plot_cost_usd_per_run"], .01)
        self.assertEqual(row["cost_basis"], "observed_subtotal")
        self.assertEqual(row["pending_judgments"], 52)

    def test_grounded_report_cannot_be_used_in_combined_accuracy_panel(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "score basis"):
                plot.summarize_report(self.report(folder), "grounded_and_judged")

    def test_unbound_or_synthetic_report_is_not_measured_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            for changes in ({"manifest_bound": False}, {"synthetic": True}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    plot.summarize_report(self.report(folder, **changes), "grounded_checks_only")
