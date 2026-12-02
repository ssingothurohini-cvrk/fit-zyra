import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "frontend"))

from anatomy import MUSCLE_ANATOMY, render_anatomy_svg
from catalog import EXERCISE_LIBRARY


EXPECTED_MUSCLES = {
    "Chest / Pectorals",
    "Front Deltoids",
    "Side Deltoids",
    "Rear Deltoids",
    "Biceps",
    "Triceps",
    "Forearms",
    "Trapezius",
    "Upper Back",
    "Middle Back",
    "Lower Back",
    "Lats",
    "Upper Abs",
    "Lower Abs",
    "Obliques",
    "Serratus Anterior",
    "Glutes",
    "Quadriceps",
    "Hamstrings",
    "Adductors",
    "Abductors",
    "Calves",
    "Tibialis Anterior",
}


class AnatomyTests(unittest.TestCase):
    def test_all_requested_muscles_have_front_or_back_exercise_profiles(self) -> None:
        self.assertEqual(set(MUSCLE_ANATOMY), EXPECTED_MUSCLES)
        library_names = {exercise["name"] for exercise in EXERCISE_LIBRARY}
        for profile in MUSCLE_ANATOMY.values():
            self.assertEqual(
                set(profile["levels"]),
                {"Beginner", "Intermediate", "Advanced"},
            )
            self.assertTrue(set(profile["library_exercises"]) <= library_names)

    def test_anatomy_svg_is_well_formed_and_highlights_selection(self) -> None:
        svg = render_anatomy_svg("Serratus Anterior")
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, "svg")
        self.assertIn('data-muscle="Serratus Anterior"', svg)
        self.assertIn('class="muscle-region is-active"', svg)
        self.assertIn("FRONT · ANTERIOR", svg)
        self.assertIn("BACK · POSTERIOR", svg)

    def test_unknown_muscle_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            render_anatomy_svg("Unknown")


if __name__ == "__main__":
    unittest.main()
