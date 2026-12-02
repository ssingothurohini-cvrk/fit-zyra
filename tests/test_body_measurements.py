import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from frontend import local_store


class BodyMeasurementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = local_store.DATABASE_PATH
        local_store.DATABASE_PATH = Path(self.temp_dir.name) / "measurements.sqlite3"
        local_store.init_store()

    def tearDown(self) -> None:
        local_store.DATABASE_PATH = self.original_database_path
        self.temp_dir.cleanup()

    def test_measurements_are_saved_and_ordered_without_touching_workout_logs(self) -> None:
        local_store.add_workout_log("Existing session", 20, 80, [])
        local_store.add_body_measurement(
            date(2026, 1, 1), weight_kg=72.5, height_cm=175, waist_cm=82
        )
        local_store.add_body_measurement(
            date(2026, 2, 1), weight_kg=71.8, hips_cm=96
        )
        local_store.init_store()

        measurements = local_store.list_body_measurements()
        self.assertEqual(measurements[0]["measured_on"], "2026-02-01")
        self.assertEqual(measurements[0]["weight_kg"], 71.8)
        self.assertEqual(measurements[1]["height_cm"], 175.0)
        self.assertEqual(len(local_store.list_workout_logs()), 1)

    def test_empty_or_invalid_measurements_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            local_store.add_body_measurement(date.today())
        with self.assertRaises(ValueError):
            local_store.add_body_measurement(date.today(), weight_kg=float("nan"))


if __name__ == "__main__":
    unittest.main()
