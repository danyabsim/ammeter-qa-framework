import unittest

from src.testing.test_framework import AmmeterTestFramework


class AmmeterTestFrameworkUnitTests(unittest.TestCase):
    def test_resolve_sampling_from_all_compatible_values(self):
        count, interval, duration = AmmeterTestFramework._resolve_sampling(
            {
                "measurements_count": 10,
                "total_duration_seconds": 4.5,
                "sampling_frequency_hz": 2.0,
            }
        )
        self.assertEqual(count, 10)
        self.assertAlmostEqual(interval, 0.5)
        self.assertAlmostEqual(duration, 4.5)

    def test_resolve_sampling_from_duration_and_frequency(self):
        count, interval, duration = AmmeterTestFramework._resolve_sampling(
            {
                "measurements_count": None,
                "total_duration_seconds": 2.0,
                "sampling_frequency_hz": 2.0,
            }
        )
        self.assertEqual(count, 5)
        self.assertAlmostEqual(interval, 0.5)
        self.assertAlmostEqual(duration, 2.0)

    def test_inconsistent_sampling_is_rejected(self):
        with self.assertRaises(ValueError):
            AmmeterTestFramework._resolve_sampling(
                {
                    "measurements_count": 10,
                    "total_duration_seconds": 1.0,
                    "sampling_frequency_hz": 2.0,
                }
            )

    def test_excess_sampling_duration_is_rejected_when_all_values_are_set(self):
        with self.assertRaises(ValueError):
            AmmeterTestFramework._resolve_sampling(
                {
                    "measurements_count": 10,
                    "total_duration_seconds": 100.0,
                    "sampling_frequency_hz": 2.0,
                }
            )

    def test_required_statistics(self):
        stats = AmmeterTestFramework._calculate_statistics([1.0, 2.0, 3.0])
        self.assertEqual(stats["mean_current_amps"], 2.0)
        self.assertEqual(stats["median_current_amps"], 2.0)
        self.assertAlmostEqual(stats["standard_deviation_amps"], 1.0)
        self.assertEqual(stats["minimum_current_amps"], 1.0)
        self.assertEqual(stats["maximum_current_amps"], 3.0)

    def test_accuracy_metrics_against_known_reference(self):
        metrics = AmmeterTestFramework._calculate_accuracy([4.0, 5.0, 6.0], 5.0)
        self.assertEqual(metrics["reference_current_amps"], 5.0)
        self.assertAlmostEqual(metrics["bias_amps"], 0.0)
        self.assertAlmostEqual(metrics["mean_absolute_error_amps"], 2.0 / 3.0)
        self.assertAlmostEqual(metrics["rmse_amps"], (2.0 / 3.0) ** 0.5)
        self.assertAlmostEqual(
            metrics["mean_absolute_percentage_error_percent"],
            (2.0 / 3.0) / 5.0 * 100.0,
        )

    def test_precision_comparison_ranks_lower_relative_spread_first(self):
        results = {
            "stable": {
                "statistics": {
                    "mean_current_amps": 10.0,
                    "standard_deviation_amps": 1.0,
                }
            },
            "noisy": {
                "statistics": {
                    "mean_current_amps": 10.0,
                    "standard_deviation_amps": 4.0,
                }
            },
        }
        comparison = AmmeterTestFramework.compare_precision(results)
        self.assertEqual(comparison[0]["ammeter_type"], "stable")
        self.assertAlmostEqual(comparison[0]["coefficient_of_variation"], 0.1)

    def test_empty_accuracy_result_is_safe(self):
        metrics = AmmeterTestFramework._calculate_accuracy([], 5.0)
        self.assertIsNone(metrics["rmse_amps"])
        self.assertIsNone(metrics["mean_absolute_error_amps"])


if __name__ == "__main__":
    unittest.main()
