import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from frontend import local_store


class MealLogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = local_store.DATABASE_PATH
        local_store.DATABASE_PATH = Path(self.temp_dir.name) / "nutrition.sqlite3"
        local_store.init_store()

    def tearDown(self) -> None:
        local_store.DATABASE_PATH = self.original_database_path
        self.temp_dir.cleanup()

    def test_meal_entries_are_local_and_daily_macros_are_aggregated(self) -> None:
        today = date(2026, 12, 2)
        local_store.add_meal_entry(
            today, "Breakfast", "Oats and yogurt", 320, 18, 42, 8
        )
        local_store.add_meal_entry(
            today, "Lunch", "Lentil bowl", 510, 24, 70, 12
        )
        local_store.add_meal_entry(
            date(2026, 12, 1), "Snack", "Fruit", 90, 1, 22, 0
        )

        self.assertEqual(len(local_store.list_meal_entries(today)), 2)
        self.assertEqual(
            local_store.get_daily_macros(today),
            {"calories": 830.0, "protein_g": 42.0, "carbs_g": 112.0, "fat_g": 20.0},
        )

    def test_invalid_empty_meals_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            local_store.add_meal_entry(date.today(), "Brunch", "Food", 100, 1, 1, 1)
        with self.assertRaises(ValueError):
            local_store.add_meal_entry(date.today(), "Dinner", "Food", 0, 0, 0, 0)
        with self.assertRaises(ValueError):
            local_store.add_meal_entry(date.today(), "Dinner", "Food", -1, 0, 0, 0)

    def test_theme_setting_survives_store_initialization_and_progress_clear(self) -> None:
        local_store.set_setting("fitness_theme", "Navy & Electric Blue")
        local_store.add_meal_entry(date.today(), "Snack", "Apple", 95, 0, 25, 0)
        local_store.clear_progress()
        local_store.init_store()

        self.assertEqual(
            local_store.get_setting("fitness_theme", "Black & Gold"),
            "Navy & Electric Blue",
        )
        self.assertEqual(local_store.list_meal_entries(), [])


if __name__ == "__main__":
    unittest.main()
