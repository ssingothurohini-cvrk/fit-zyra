import sys
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(PROJECT_ROOT / "frontend"),
    str(PROJECT_ROOT / "backend"),
]

import local_store
from catalog import EXERCISE_LIBRARY


class StreamlitFeatureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = local_store.DATABASE_PATH
        local_store.DATABASE_PATH = Path(self.temp_dir.name) / "streamlit.sqlite3"
        local_store.init_store()
        self.app_path = str(PROJECT_ROOT / "frontend" / "app.py")

    def tearDown(self) -> None:
        local_store.DATABASE_PATH = self.original_database_path
        self.temp_dir.cleanup()

    def test_exercise_difficulty_filter_limits_library_cards(self) -> None:
        app = AppTest.from_file(self.app_path, default_timeout=20)
        app.session_state["current_page"] = "Exercise Library"
        app.run()
        app.selectbox(key="workout_difficulty").select("Beginner").run()

        shown_cards = sum(
            1 for button in app.button if button.key.startswith("library_plan_")
        )
        expected_cards = sum(
            1 for exercise in EXERCISE_LIBRARY if exercise["difficulty"] == "Beginner"
        )
        self.assertFalse(app.exception)
        self.assertEqual(shown_cards, expected_cards)

    def test_nutrition_form_and_theme_selection_persist(self) -> None:
        app = AppTest.from_file(self.app_path, default_timeout=20)
        app.session_state["current_page"] = "Nutrition"
        app.run()
        app.text_input(key="meal_log_food").set_value("Yogurt bowl")
        app.number_input(key="meal_log_calories").set_value(300.0)
        app.number_input(key="meal_log_protein").set_value(18.0)
        app.button(key="FormSubmitter:meal_log_form-Add meal to log").click().run()
        self.assertFalse(app.exception)
        meals = local_store.list_meal_entries()
        self.assertEqual(len(meals), 1)
        self.assertEqual(meals[0]["food_name"], "Yogurt bowl")
        self.assertEqual(local_store.get_daily_macros()["protein_g"], 18.0)

        app.session_state["current_page"] = "Settings"
        app.run()
        app.selectbox(key="fitness_theme_choice").select("Navy & Electric Blue")
        app.button(key="FormSubmitter:fitness_theme_form-Save theme").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(
            local_store.get_setting("fitness_theme", "Black & Gold"),
            "Navy & Electric Blue",
        )


if __name__ == "__main__":
    unittest.main()
