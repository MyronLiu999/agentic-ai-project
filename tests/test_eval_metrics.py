import math
import unittest


class EvaluationMetricsTests(unittest.TestCase):
    def test_percentiles_are_interpolated_and_reject_empty_samples(self):
        from eval.metrics import percentile
        self.assertEqual(percentile([4, 1, 2, 3], 50), 2.5)
        self.assertAlmostEqual(percentile([4, 1, 2, 3], 99), 3.97)
        self.assertEqual(percentile([7], 99), 7)
        with self.assertRaises(ValueError): percentile([], 99)
        with self.assertRaises(ValueError): percentile([1], 101)

    def test_combinatorial_rates_not_power_of_single_run_rate(self):
        from eval.metrics import pass_rates
        self.assertEqual(pass_rates(5, 3, 2), {"pass_at_k": 0.9, "pass_all_k": 0.3})
        self.assertEqual(pass_rates(3, 0, 3), {"pass_at_k": 0.0, "pass_all_k": 0.0})
        self.assertEqual(pass_rates(3, 3, 3), {"pass_at_k": 1.0, "pass_all_k": 1.0})

    def test_invalid_counts_do_not_silently_make_a_score(self):
        from eval.metrics import pass_rates
        for args in [(0, 0, 1), (2, 3, 1), (2, -1, 1), (2, 1, 3), (2, 1, 0), (2.5, 1, 1), (True, 1, 1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                pass_rates(*args)

    def test_interval_uses_sample_spread_and_does_not_invent_singleton_certainty(self):
        from eval.metrics import interval
        result = interval([0.0, 0.5, 1.0])
        self.assertEqual(result["n"], 3)
        self.assertEqual(result["mean"], 0.5)
        self.assertEqual(result["sd"], 0.5)
        self.assertAlmostEqual(result["low"], 0.5 - 1.96 * 0.5 / math.sqrt(3))
        self.assertAlmostEqual(result["high"], 0.5 + 1.96 * 0.5 / math.sqrt(3))
        self.assertIsNone(interval([1.0])["low"])
        for values in [[], [float('nan')], [float('inf')]]:
            with self.assertRaises(ValueError):
                interval(values)

    def test_difference_uses_both_arms_spread(self):
        from eval.metrics import difference
        result = difference([0, 0.5, 1], [0.5, 1, 1])
        self.assertAlmostEqual(result["mean"], 1 / 3)
        self.assertAlmostEqual(result["low"], 1 / 3 - 1.96 * math.sqrt(1 / 9))

    def test_gate_requires_interval_to_clear_bar(self):
        from eval.metrics import threshold_verdict, regression
        self.assertEqual(threshold_verdict({"low": .81, "high": .95}, .8), "met")
        self.assertEqual(threshold_verdict({"low": .6, "high": .79}, .8), "missed")
        self.assertEqual(threshold_verdict({"low": .8, "high": .9}, .8), "unsettled")
        self.assertEqual(threshold_verdict({"low": None, "high": None}, .8), "unsettled")
        self.assertTrue(regression({"low": -.2, "high": -.01}))
        self.assertFalse(regression({"low": -.2, "high": .01}))

    def test_sizing_scales_pilot_spread_and_rounds_up(self):
        from eval.metrics import size_sweeps
        result = size_sweeps([.4, .6, .8], 5, 20, .1, 3)
        self.assertAlmostEqual(result["scaled_sd"], .1)
        self.assertEqual(result["sweeps_per_arm"], 16)
        self.assertEqual(result["runs_both_arms"], 640)

    def test_zero_spread_uses_one_task_worth_and_at_least_k_sweeps(self):
        from eval.metrics import size_sweeps
        result = size_sweeps([1, 1, 1], 5, 20, .1, 3)
        self.assertEqual(result["scaled_sd"], .05)
        self.assertTrue(result["zero_spread_fallback"])
        self.assertEqual(result["sweeps_per_arm"], 4)
        self.assertEqual(size_sweeps([1, 1, 1], 5, 100, .1, 5)["sweeps_per_arm"], 5)

    def test_sizing_requires_three_sweeps_and_positive_inputs(self):
        from eval.metrics import size_sweeps
        for args in [([1, 1], 5, 20, .1, 3), ([1, 1, 1], 0, 20, .1, 3),
                     ([1, 1, 1], 5, 0, .1, 3), ([1, 1, 1], 5, 20, 0, 3),
                     ([1, 1, 1.1], 5, 20, .1, 3)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                size_sweeps(*args)
