import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

import requests

QUEUE_API = "https://queue.fal.run"
_MODEL_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*$")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


class VideoProviderError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ProviderJob:
    request_id: str
    status_url: str
    response_url: str
    queue_position: int | None = None


@dataclass(frozen=True)
class ProviderStatus:
    status: str
    queue_position: int | None = None
    error: str | None = None


class VideoGenerationProvider(Protocol):
    name: str

    def submit(self, payload: dict[str, object]) -> ProviderJob: ...

    def get_status(self, job: ProviderJob) -> ProviderStatus: ...

    def get_video_url(self, job: ProviderJob) -> str: ...

    def download_video(self, video_url: str, destination: Path, max_bytes: int) -> int: ...


class FalVideoProvider:
    name = "fal.ai"

    def __init__(self, api_key: str, model: str) -> None:
        if not api_key.strip():
            raise VideoProviderError(
                "Video generation is not configured. Add FAL_KEY to the backend .env.",
                status_code=503,
            )
        if not _MODEL_PATTERN.fullmatch(model):
            raise VideoProviderError(
                "The configured video model identifier is invalid.", status_code=503
            )
        self._api_key = api_key.strip()
        self._model = model

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Key {self._api_key}",
            "Content-Type": "application/json",
        }

    def _provider_request(self, method: str, url: str, **kwargs: object) -> requests.Response:
        try:
            response = requests.request(method, url, timeout=(10, 60), **kwargs)
        except requests.Timeout as error:
            raise VideoProviderError("The video provider timed out. Try again shortly.") from error
        except requests.RequestException as error:
            raise VideoProviderError("The video provider could not be reached.") from error
        if response.status_code in {401, 403}:
            raise VideoProviderError(
                "The video provider rejected its backend credentials. Check FAL_KEY.",
                status_code=503,
            )
        if response.status_code == 429:
            raise VideoProviderError(
                "The video provider is rate-limiting requests. Try again later.",
                status_code=429,
            )
        if not response.ok:
            raise VideoProviderError(
                f"The video provider returned HTTP {response.status_code}."
            )
        return response

    def submit(self, payload: dict[str, object]) -> ProviderJob:
        response = self._provider_request(
            "POST",
            f"{QUEUE_API}/{self._model}",
            headers=self._headers(),
            json=payload,
        )
        try:
            result = response.json()
            request_id = str(result["request_id"])
            status_url = str(result["status_url"])
            response_url = str(result["response_url"])
            queue_position = result.get("queue_position")
        except (ValueError, KeyError, TypeError) as error:
            raise VideoProviderError(
                "The video provider returned an invalid queue response."
            ) from error
        if (
            not request_id
            or not _REQUEST_ID_PATTERN.fullmatch(request_id)
            or not self._valid_queue_url(status_url, "status")
            or not self._valid_queue_url(response_url, "response")
            or self._queue_job_id(status_url, "status") != request_id
            or self._queue_job_id(response_url, "response") != request_id
        ):
            raise VideoProviderError(
                "The video provider returned an invalid job reference."
            )
        if queue_position is not None and (
            not isinstance(queue_position, int) or queue_position < 0
        ):
            queue_position = None
        return ProviderJob(request_id, status_url, response_url, queue_position)

    def _valid_queue_url(self, url: str, endpoint: str) -> bool:
        parsed = urlparse(url)
        return (
            parsed.scheme == "https"
            and parsed.hostname == "queue.fal.run"
            and parsed.port is None
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
            and self._queue_job_id(url, endpoint) is not None
        )

    def _queue_job_id(self, url: str, endpoint: str) -> str | None:
        path = urlparse(url).path
        prefix = f"/{self._model}/requests/"
        if not path.startswith(prefix):
            return None
        request_id = path[len(prefix) :]
        if endpoint == "status":
            if not request_id.endswith("/status"):
                return None
            request_id = request_id[: -len("/status")]
        elif endpoint != "response" or "/" in request_id:
            return None
        return request_id if _REQUEST_ID_PATTERN.fullmatch(request_id) else None

    def _job_from_persisted(self, status_url: str, response_url: str) -> ProviderJob:
        if not self._valid_queue_url(status_url, "status") or not self._valid_queue_url(
            response_url, "response"
        ):
            raise VideoProviderError("Stored provider job URLs are invalid.")
        request_id = status_url.rsplit("/requests/", 1)[-1].removesuffix("/status")
        return ProviderJob(request_id, status_url, response_url)

    def get_status(self, job: ProviderJob) -> ProviderStatus:
        if (
            not self._valid_queue_url(job.status_url, "status")
            or self._queue_job_id(job.status_url, "status") != job.request_id
        ):
            raise VideoProviderError("Stored provider status URL is invalid.")
        response = self._provider_request(
            "GET", job.status_url, headers={"Authorization": f"Key {self._api_key}"}
        )
        try:
            result = response.json()
            state = result["status"]
        except (ValueError, KeyError, TypeError) as error:
            raise VideoProviderError(
                "The video provider returned an invalid job status."
            ) from error
        if state == "IN_QUEUE":
            queue_position = result.get("queue_position")
            if not isinstance(queue_position, int) or queue_position < 0:
                queue_position = None
            return ProviderStatus("queued", queue_position)
        if state == "IN_PROGRESS":
            return ProviderStatus("processing")
        if state == "COMPLETED":
            if result.get("error"):
                return ProviderStatus("failed", error="The provider could not generate this video.")
            return ProviderStatus("completed")
        return ProviderStatus(
            "failed", error="The provider returned an unknown video job status."
        )

    def get_video_url(self, job: ProviderJob) -> str:
        if (
            not self._valid_queue_url(job.response_url, "response")
            or self._queue_job_id(job.response_url, "response") != job.request_id
        ):
            raise VideoProviderError("Stored provider result URL is invalid.")
        response = self._provider_request(
            "GET", job.response_url, headers={"Authorization": f"Key {self._api_key}"}
        )
        try:
            video_url = str(response.json()["video"]["url"])
        except (ValueError, KeyError, TypeError) as error:
            raise VideoProviderError(
                "The provider completed the job without a usable video."
            ) from error
        parsed = urlparse(video_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or not (
                parsed.hostname == "fal.media"
                or parsed.hostname.endswith(".fal.media")
            )
            or parsed.port is not None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise VideoProviderError("The provider returned an unsafe video URL.")
        return video_url

    def download_video(self, video_url: str, destination: Path, max_bytes: int) -> int:
        parsed = urlparse(video_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or not (
                parsed.hostname == "fal.media"
                or parsed.hostname.endswith(".fal.media")
            )
            or parsed.port is not None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise VideoProviderError("The provider returned an unsafe video URL.")
        try:
            response = requests.get(
                video_url,
                timeout=(10, 90),
                stream=True,
                allow_redirects=False,
            )
        except requests.Timeout as error:
            raise VideoProviderError("Downloading the generated video timed out.") from error
        except requests.RequestException as error:
            raise VideoProviderError("The generated video could not be downloaded.") from error
        if response.status_code != 200:
            response.close()
            raise VideoProviderError(
                f"The video download returned HTTP {response.status_code}."
            )
        content_length = response.headers.get("Content-Length")
        if content_length:
            try:
                if int(content_length) > max_bytes:
                    response.close()
                    raise VideoProviderError(
                        "The generated video exceeds the available local storage."
                    )
            except ValueError:
                response.close()
                raise VideoProviderError("The video provider returned an invalid file size.")
        temp_path = destination.with_suffix(destination.suffix + ".part")
        downloaded = 0
        prefix = bytearray()
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with temp_path.open("wb") as file:
                for chunk in response.iter_content(chunk_size=1024 * 512):
                    if not chunk:
                        continue
                    downloaded += len(chunk)
                    if downloaded > max_bytes:
                        raise VideoProviderError(
                            "The generated video exceeds the available local storage."
                        )
                    if len(prefix) < 12:
                        prefix.extend(chunk[: 12 - len(prefix)])
                    file.write(chunk)
            if len(prefix) < 12 or prefix[4:8] != b"ftyp":
                raise VideoProviderError("The provider result is not a valid MP4 video.")
            temp_path.replace(destination)
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
        finally:
            response.close()
        return downloaded
