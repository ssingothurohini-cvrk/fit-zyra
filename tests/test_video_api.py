import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.api import routes_videos
from app.main import app
from app.services import video_library
from app.services.video_provider import ProviderJob, ProviderStatus

VALID_MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 24


class FakeVideoProvider:
    def __init__(self) -> None:
        self.remote_status = ProviderStatus("queued", queue_position=1)

    def submit(self, payload: dict[str, object]) -> ProviderJob:
        return ProviderJob(
            "remote-job-1",
            "https://queue.fal.run/fal-ai/veo3.1/requests/remote-job-1/status",
            "https://queue.fal.run/fal-ai/veo3.1/requests/remote-job-1",
            1,
        )

    def get_status(self, job: ProviderJob) -> ProviderStatus:
        return self.remote_status

    def get_video_url(self, job: ProviderJob) -> str:
        return "https://v3b.fal.media/files/demo.mp4"

    def download_video(self, video_url: str, destination: Path, max_bytes: int) -> int:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(VALID_MP4)
        return len(VALID_MP4)


class VideoApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.patches = [
            patch.object(video_library, "DATABASE_PATH", root / "videos.sqlite3"),
            patch.object(video_library, "VIDEO_UPLOAD_DIRECTORY", root / "uploads"),
            patch.object(video_library, "VIDEO_GENERATED_DIRECTORY", root / "generated"),
            patch.object(routes_videos, "MAX_VIDEO_UPLOAD_BYTES", 1024),
            patch.object(routes_videos, "MAX_VIDEO_STORAGE_BYTES", 4096),
        ]
        for patcher in self.patches:
            patcher.start()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        for patcher in reversed(self.patches):
            patcher.stop()
        self.temp_dir.cleanup()

    def test_video_upload_stream_and_delete_endpoints(self) -> None:
        response = self.client.post(
            "/api/videos/upload",
            data={
                "title": "Squat clip",
                "description": "Side view",
                "muscle_group": "Quadriceps",
                "category": "Exercise demonstration",
                "difficulty": "Beginner",
                "tags": "legs, form",
            },
            files={"file": ("squat.mp4", VALID_MP4, "video/mp4")},
        )
        self.assertEqual(response.status_code, 201, response.text)
        video_id = response.json()["id"]
        streamed = self.client.get(f"/api/videos/{video_id}/stream")
        self.assertEqual(streamed.status_code, 200)
        self.assertEqual(streamed.content, VALID_MP4)
        removed = self.client.delete(f"/api/videos/{video_id}")
        self.assertEqual(removed.status_code, 204)
        self.assertEqual(
            self.client.get(f"/api/videos/{video_id}/stream").status_code, 404
        )

    def test_generation_is_queued_then_saved_without_live_provider_calls(self) -> None:
        provider = FakeVideoProvider()
        with (
            patch.object(routes_videos, "FAL_KEY", "test-key"),
            patch.object(routes_videos, "_provider", return_value=provider),
        ):
            submitted = self.client.post(
                "/api/video-jobs",
                json={
                    "exercise_name": "Squat",
                    "muscle_group": "Quadriceps",
                    "fitness_level": "Beginner",
                    "exercise_type": "Strength",
                    "camera_angle": "Side view",
                    "style": "Realistic gym demo",
                    "duration_seconds": 8,
                    "aspect_ratio": "16:9",
                    "resolution": "720p",
                },
            )
            self.assertEqual(submitted.status_code, 202, submitted.text)
            job_id = submitted.json()["id"]
            self.assertEqual(submitted.json()["status"], "queued")
            self.assertEqual(submitted.json()["provider_job_id"], "remote-job-1")

            provider.remote_status = ProviderStatus("completed")
            completed = self.client.get(f"/api/video-jobs/{job_id}")
            self.assertEqual(completed.status_code, 200, completed.text)
            self.assertEqual(completed.json()["status"], "completed")
            preview = self.client.get(f"/api/video-jobs/{job_id}/preview")
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(preview.content, VALID_MP4)
            saved = self.client.post(f"/api/video-jobs/{job_id}/save")
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["kind"], "generated")
            self.assertEqual(
                len(self.client.get("/api/videos?kind=generated").json()), 1
            )

    def test_video_generation_requires_backend_credential(self) -> None:
        with patch.object(routes_videos, "FAL_KEY", ""):
            response = self.client.post(
                "/api/video-jobs",
                json={
                    "exercise_name": "Squat",
                    "muscle_group": "Quadriceps",
                    "fitness_level": "Beginner",
                    "exercise_type": "Strength",
                    "camera_angle": "Side view",
                    "style": "Realistic gym demo",
                },
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("FAL_KEY", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
