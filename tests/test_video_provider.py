import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.video_provider import FalVideoProvider, ProviderJob, VideoProviderError


class FalVideoProviderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = FalVideoProvider("test-key", "fal-ai/veo3.1")

    def test_submit_returns_persistent_queue_job_and_sends_model_parameters(self) -> None:
        response = Mock()
        response.ok = True
        response.json.return_value = {
            "request_id": "job-123",
            "status_url": "https://queue.fal.run/fal-ai/veo3.1/requests/job-123/status",
            "response_url": "https://queue.fal.run/fal-ai/veo3.1/requests/job-123",
            "queue_position": 3,
        }
        with patch(
            "app.services.video_provider.requests.request", return_value=response
        ) as request:
            job = self.provider.submit(
                {"prompt": "demonstrate a squat", "duration": "8s"}
            )

        self.assertEqual(job.request_id, "job-123")
        self.assertEqual(job.queue_position, 3)
        self.assertEqual(request.call_args.args[0], "POST")
        self.assertEqual(
            request.call_args.kwargs["json"],
            {"prompt": "demonstrate a squat", "duration": "8s"},
        )
        self.assertIn("Authorization", request.call_args.kwargs["headers"])

    def test_queue_state_maps_to_explicit_app_state(self) -> None:
        response = Mock()
        response.ok = True
        response.json.return_value = {"status": "IN_QUEUE", "queue_position": 2}
        job = ProviderJob(
            "job-123",
            "https://queue.fal.run/fal-ai/veo3.1/requests/job-123/status",
            "https://queue.fal.run/fal-ai/veo3.1/requests/job-123",
        )
        with patch(
            "app.services.video_provider.requests.request", return_value=response
        ):
            status = self.provider.get_status(job)
        self.assertEqual(status.status, "queued")
        self.assertEqual(status.queue_position, 2)

    def test_unsafe_provider_urls_are_rejected_before_fetching(self) -> None:
        self.assertFalse(
            self.provider._valid_queue_url(
                "https://example.com/fal-ai/veo3.1/requests/id/status", "status"
            )
        )
        with self.assertRaises(VideoProviderError):
            self.provider.download_video(
                "https://example.com/video.mp4", Path("video.mp4"), 1024
            )

    def test_provider_video_is_downloaded_and_signature_checked(self) -> None:
        payload = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 24
        response = Mock()
        response.status_code = 200
        response.headers = {"Content-Length": str(len(payload))}
        response.iter_content.return_value = [payload]
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "generated.mp4"
            with patch(
                "app.services.video_provider.requests.get", return_value=response
            ):
                size = self.provider.download_video(
                    "https://v3b.fal.media/files/demo.mp4",
                    destination,
                    1024,
                )
            self.assertEqual(size, len(payload))
            self.assertEqual(destination.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
