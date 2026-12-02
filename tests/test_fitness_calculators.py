import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from frontend.calculators import calculate_bmi, estimate_daily_calories


class FitnessCalculatorTests(unittest.TestCase):
    def test_bmi_uses_kg_and_centimeters(self) -> None:
        self.assertAlmostEqual(calculate_bmi(72, 180), 22.2222, places=3)

    def test_bmi_rejects_non_positive_measurements(self) -> None:
        with self.assertRaises(ValueError):
            calculate_bmi(0, 170)

    def test_daily_calories_returns_resting_and_maintenance_estimates(self) -> None:
        self.assertEqual(
            estimate_daily_calories(60, 165, 30, "female", 1.55),
            (1320, 2046),
        )

    def test_daily_calories_rejects_non_adult_age(self) -> None:
        with self.assertRaises(ValueError):
            estimate_daily_calories(60, 165, 17, "female", 1.2)


if __name__ == "__main__":
    unittest.main()
