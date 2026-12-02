import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services import video_library


VALID_MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 24


class VideoLibraryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.original_database_path = video_library.DATABASE_PATH
        self.original_upload_dir = video_library.VIDEO_UPLOAD_DIRECTORY
        self.original_generated_dir = video_library.VIDEO_GENERATED_DIRECTORY
        video_library.DATABASE_PATH = root / "videos.sqlite3"
        video_library.VIDEO_UPLOAD_DIRECTORY = root / "uploads"
        video_library.VIDEO_GENERATED_DIRECTORY = root / "generated"
        video_library.init_video_store()

    def tearDown(self) -> None:
        video_library.DATABASE_PATH = self.original_database_path
        video_library.VIDEO_UPLOAD_DIRECTORY = self.original_upload_dir
        video_library.VIDEO_GENERATED_DIRECTORY = self.original_generated_dir
        self.temp_dir.cleanup()

    def test_upload_metadata_and_file_are_stored_and_filterable(self) -> None:
        asset = video_library.add_uploaded_video(
            filename=r"C:\camera\squat.mp4",
            title="Squat reference",
            description="Side view",
            muscle_group="Quadriceps",
            category="Exercise demonstration",
            difficulty="Beginner",
            tags=["form", "legs"],
            content_type="video/mp4",
            content=VALID_MP4,
        )

        self.assertEqual(asset["kind"], "uploaded")
        self.assertEqual(asset["original_filename"], "squat.mp4")
        self.assertEqual(asset["tags"], ["form", "legs"])
        self.assertTrue(
            video_library.safe_asset_path(
                "uploaded", asset["storage_filename"]
            ).is_file()
        )
        self.assertEqual(
            len(video_library.list_video_assets(kind="uploaded", difficulty="Beginner")),
            1,
        )
        self.assertEqual(video_library.video_storage_bytes(), len(VALID_MP4))

    def test_invalid_signatures_and_paths_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            video_library.validate_video_upload(
                "bad.mp4", "video/mp4", b"not a video"
            )
        with self.assertRaises(ValueError):
            video_library.safe_asset_path("uploaded", "..\\secret.mp4")
        with self.assertRaises(ValueError):
            video_library.validate_video_upload(
                "clip.mp4", "video/webm", VALID_MP4
            )

    def test_upload_delete_removes_file_and_metadata(self) -> None:
        asset = video_library.add_uploaded_video(
            "demo.mp4",
            "Demo",
            "",
            "Chest",
            "Form reference",
            "Beginner",
            [],
            "video/mp4",
            VALID_MP4,
        )
        path = video_library.safe_asset_path("uploaded", asset["storage_filename"])

        self.assertTrue(video_library.delete_uploaded_video(asset["id"]))
        self.assertFalse(path.exists())
        self.assertIsNone(video_library.get_video_asset(asset["id"]))
        self.assertFalse(video_library.delete_uploaded_video(asset["id"]))

    def test_saving_completed_generation_is_idempotent(self) -> None:
        request = {
            "exercise_name": "Squat",
            "muscle_group": "Quadriceps",
            "fitness_level": "Beginner",
            "exercise_type": "Strength",
            "camera_angle": "Side view",
            "style": "Realistic gym demo",
            "duration_seconds": 8,
            "aspect_ratio": "16:9",
            "resolution": "720p",
        }
        job = video_library.create_video_job(request, "Test prompt")
        video_library.VIDEO_GENERATED_DIRECTORY.mkdir(parents=True, exist_ok=True)
        output = video_library.safe_asset_path("generated", "demo.mp4")
        output.write_bytes(VALID_MP4)
        video_library.update_video_job(
            job["id"], status="completed", output_filename="demo.mp4"
        )

        first = video_library.save_generated_video(job["id"])
        second = video_library.save_generated_video(job["id"])
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["kind"], "generated")
        self.assertEqual(
            len(video_library.list_video_assets(kind="generated")), 1
        )

    def test_deleting_saved_generation_removes_file_and_marks_job_unavailable(self) -> None:
        request = {
            "exercise_name": "Press",
            "muscle_group": "Chest",
            "fitness_level": "Beginner",
            "exercise_type": "Strength",
            "camera_angle": "Front view",
            "style": "Clean instructional",
            "duration_seconds": 6,
            "aspect_ratio": "16:9",
            "resolution": "720p",
        }
        job = video_library.create_video_job(request, "Test prompt")
        video_library.VIDEO_GENERATED_DIRECTORY.mkdir(parents=True, exist_ok=True)
        output = video_library.safe_asset_path("generated", "saved.mp4")
        output.write_bytes(VALID_MP4)
        video_library.update_video_job(
            job["id"], status="completed", output_filename="saved.mp4"
        )
        asset = video_library.save_generated_video(job["id"])

        self.assertTrue(video_library.delete_video_asset(asset["id"]))
        self.assertFalse(output.exists())
        self.assertEqual(video_library.get_video_job(job["id"])["status"], "failed")
        self.assertIsNone(video_library.get_video_job(job["id"])["output_filename"])
        self.assertEqual(video_library.list_video_assets(kind="generated"), [])


if __name__ == "__main__":
    unittest.main()
