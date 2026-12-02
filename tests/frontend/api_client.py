import os
from typing import Any

import requests

API_BASE_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = 90
MAX_CHAT_HISTORY_TURNS = 8
MAX_CHAT_HISTORY_CHARS = 32_000


class APIClientError(RuntimeError):
    pass


def _request(method: str, path: str, **kwargs: Any) -> Any:
    timeout = kwargs.pop("timeout", REQUEST_TIMEOUT)
    try:
        response = requests.request(
            method,
            f"{API_BASE_URL}{path}",
            timeout=timeout,
            **kwargs,
        )
    except requests.Timeout as error:
        raise APIClientError("The backend took too long to respond. Please try again.") from error
    except requests.ConnectionError as error:
        raise APIClientError(
            "Cannot connect to the backend. Start the FastAPI server and try again."
        ) from error
    except requests.RequestException as error:
        raise APIClientError("A network error occurred while contacting the backend.") from error

    if not response.ok:
        try:
            error_body = response.json()
            detail = (
                error_body.get("detail", "The request could not be completed.")
                if isinstance(error_body, dict)
                else "The request could not be completed."
            )
        except ValueError:
            detail = "The backend returned an unexpected response."
        raise APIClientError(str(detail))
    if response.status_code == 204:
        return None
    try:
        return response.json()
    except ValueError as error:
        raise APIClientError("The backend returned invalid JSON.") from error


def upload_document(filename: str, content: bytes) -> dict[str, Any]:
    return _request(
        "POST",
        "/api/documents/upload",
        files={"file": (filename, content)},
        timeout=300,
    )


def get_documents() -> list[dict[str, Any]]:
    return _request("GET", "/api/documents")


def get_document_preview(document_id: str) -> dict[str, Any]:
    return _request("GET", f"/api/documents/{document_id}/preview")


def prepare_chat_history(history: list[dict[str, str]] | None) -> list[dict[str, str]]:
    if not history:
        return []

    recent = history[-MAX_CHAT_HISTORY_TURNS:]
    retained: list[dict[str, str]] = []
    total_characters = 0
    for turn in reversed(recent):
        role = turn.get("role")
        content = turn.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str) or not content:
            raise APIClientError("Conversation history is invalid. Clear the chat and try again.")
        if len(content) + total_characters > MAX_CHAT_HISTORY_CHARS:
            break
        retained.append({"role": role, "content": content})
        total_characters += len(content)
    return list(reversed(retained))


def ask_question(
    question: str,
    history: list[dict[str, str]] | None = None,
    mode: str = "documents",
) -> dict[str, Any]:
    return _request(
        "POST",
        "/api/chat",
        json={
            "question": question,
            "history": prepare_chat_history(history),
            "mode": mode,
        },
    )


def transcribe_audio(
    filename: str, content: bytes, content_type: str = "audio/wav"
) -> dict[str, Any]:
    return _request(
        "POST",
        "/api/chat/transcribe",
        files={"file": (filename, content, content_type)},
        timeout=120,
    )


def remove_document(document_id: str) -> None:
    _request("DELETE", f"/api/documents/{document_id}")


def get_health() -> dict[str, Any]:
    return _request("GET", "/health")


def get_video_limits() -> dict[str, Any]:
    return _request("GET", "/api/videos/limits")


def list_videos(
    kind: str | None = None,
    q: str = "",
    muscle_group: str = "",
    category: str = "",
    difficulty: str = "",
    sort: str = "newest",
) -> list[dict[str, Any]]:
    params = {
        "kind": kind,
        "q": q or None,
        "muscle_group": muscle_group or None,
        "category": category or None,
        "difficulty": difficulty or None,
        "sort": sort,
    }
    return _request("GET", "/api/videos", params=params)


def upload_video(
    filename: str,
    content: bytes,
    content_type: str,
    metadata: dict[str, str],
) -> dict[str, Any]:
    return _request(
        "POST",
        "/api/videos/upload",
        files={"file": (filename, content, content_type)},
        data=metadata,
        timeout=180,
    )


def delete_video(video_id: str) -> None:
    _request("DELETE", f"/api/videos/{video_id}")


def create_video_job(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/api/video-jobs", json=payload, timeout=120)


def get_video_jobs() -> list[dict[str, Any]]:
    return _request("GET", "/api/video-jobs")


def refresh_video_job(job_id: str) -> dict[str, Any]:
    return _request("GET", f"/api/video-jobs/{job_id}", timeout=180)


def save_video_job(job_id: str) -> dict[str, Any]:
    return _request("POST", f"/api/video-jobs/{job_id}/save")


def retry_video_job(job_id: str) -> dict[str, Any]:
    return _request("POST", f"/api/video-jobs/{job_id}/retry", timeout=120)
