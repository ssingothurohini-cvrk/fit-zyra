import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Any
from uuid import uuid4

from app.config import (
    PROJECT_ROOT,
    VIDEO_GENERATED_DIRECTORY,
    VIDEO_UPLOAD_DIRECTORY,
)

DATABASE_PATH = PROJECT_ROOT / "fitness_data.sqlite3"
VIDEO_CATEGORIES = {
    "Exercise demonstration",
    "Workout clip",
    "Form reference",
    "Other",
}
DIFFICULTIES = {"Beginner", "Intermediate", "Advanced"}
_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm"}
_ALLOWED_MIME_TYPES = {
    ".mp4": {"video/mp4", "application/octet-stream"},
    ".mov": {"video/quicktime", "video/mp4", "application/octet-stream"},
    ".webm": {"video/webm", "application/octet-stream"},
}


def _connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def init_video_store() -> None:
    connection = _connect()
    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS video_assets (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL CHECK (kind IN ('uploaded', 'generated')),
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                muscle_group TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                tags_json TEXT NOT NULL DEFAULT '[]',
                original_filename TEXT NOT NULL,
                storage_filename TEXT NOT NULL UNIQUE,
                content_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
                created_at TEXT NOT NULL,
                source_job_id TEXT UNIQUE
            );
            CREATE INDEX IF NOT EXISTS idx_video_assets_kind_created
                ON video_assets (kind, created_at DESC);
            CREATE TABLE IF NOT EXISTS video_jobs (
                id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                provider_job_id TEXT,
                provider_status_url TEXT,
                provider_result_url TEXT,
                status TEXT NOT NULL CHECK (
                    status IN ('queued', 'processing', 'completed', 'failed')
                ),
                queue_position INTEGER,
                exercise_name TEXT NOT NULL,
                muscle_group TEXT NOT NULL,
                fitness_level TEXT NOT NULL,
                exercise_type TEXT NOT NULL,
                camera_angle TEXT NOT NULL,
                style TEXT NOT NULL,
                duration_seconds INTEGER NOT NULL,
                aspect_ratio TEXT NOT NULL,
                resolution TEXT NOT NULL,
                prompt TEXT NOT NULL,
                error TEXT,
                output_filename TEXT,
                saved_video_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (saved_video_id) REFERENCES video_assets(id)
            );
            CREATE INDEX IF NOT EXISTS idx_video_jobs_created
                ON video_jobs (created_at DESC);
            """
        )
        connection.commit()
    finally:
        connection.close()


def safe_asset_path(kind: str, filename: str) -> Path:
    if kind not in {"uploaded", "generated"} or Path(filename).name != filename:
        raise ValueError("Invalid video storage reference.")
    if not filename or filename in {".", ".."}:
        raise ValueError("Invalid video storage reference.")
    directory = (
        VIDEO_UPLOAD_DIRECTORY if kind == "uploaded" else VIDEO_GENERATED_DIRECTORY
    ).resolve()
    path = (directory / filename).resolve()
    if path.parent != directory:
        raise ValueError("Invalid video storage reference.")
    return path


def video_storage_bytes() -> int:
    total = 0
    for directory in (VIDEO_UPLOAD_DIRECTORY, VIDEO_GENERATED_DIRECTORY):
        if not directory.exists():
            continue
        for path in directory.iterdir():
            if path.is_file() and not path.is_symlink():
                total += path.stat().st_size
    return total


def validate_video_upload(
    filename: str, content_type: str, content: bytes
) -> tuple[str, str, str]:
    basename = PureWindowsPath(filename.replace("/", "\\")).name
    extension = Path(basename).suffix.lower()
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    if extension not in _ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError("Upload an MP4, MOV, or WebM video.")
    if mime not in _ALLOWED_MIME_TYPES[extension]:
        raise ValueError("The uploaded file type does not match its video extension.")
    if not content:
        raise ValueError("The uploaded video is empty.")
    if extension == ".webm":
        if not content.startswith(b"\x1a\x45\xdf\xa3"):
            raise ValueError("The uploaded file is not a valid WebM video.")
        stored_type = "video/webm"
    else:
        if len(content) < 12 or content[4:8] != b"ftyp":
            raise ValueError("The uploaded file is not a valid MP4/MOV video.")
        stored_type = "video/quicktime" if extension == ".mov" else "video/mp4"
    return basename, extension, stored_type


def add_uploaded_video(
    filename: str,
    title: str,
    description: str,
    muscle_group: str,
    category: str,
    difficulty: str,
    tags: list[str],
    content_type: str,
    content: bytes,
) -> dict[str, Any]:
    basename, extension, stored_type = validate_video_upload(
        filename, content_type, content
    )
    if category not in VIDEO_CATEGORIES:
        raise ValueError("Choose a supported video category.")
    if difficulty not in DIFFICULTIES:
        raise ValueError("Choose a supported difficulty.")
    clean_title = title.strip()[:120]
    if not clean_title:
        raise ValueError("A video title is required.")
    video_id = uuid4().hex
    storage_name = f"{video_id}{extension}"
    path = safe_asset_path("uploaded", storage_name)
    VIDEO_UPLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    clean_tags = list(dict.fromkeys(tag.strip()[:40] for tag in tags if tag.strip()))[:20]
    try:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO video_assets (
                    id, kind, title, description, muscle_group, category, difficulty,
                    tags_json, original_filename, storage_filename, content_type,
                    size_bytes, created_at
                ) VALUES (?, 'uploaded', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    video_id,
                    clean_title,
                    description.strip()[:1000],
                    muscle_group.strip()[:80],
                    category,
                    difficulty,
                    json.dumps(clean_tags, ensure_ascii=False),
                    basename[:255],
                    storage_name,
                    stored_type,
                    len(content),
                    now,
                ),
            )
            connection.commit()
        finally:
            connection.close()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return get_video_asset(video_id)  # type: ignore[return-value]


def _asset_from_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    asset = dict(row)
    asset["tags"] = json.loads(asset.pop("tags_json"))
    return asset


def get_video_asset(video_id: str) -> dict[str, Any] | None:
    if not _ID_PATTERN.fullmatch(video_id):
        return None
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT * FROM video_assets WHERE id = ?", (video_id,)
        ).fetchone()
        return _asset_from_row(row)
    finally:
        connection.close()


def list_video_assets(
    kind: str | None = None,
    query: str = "",
    muscle_group: str = "",
    category: str = "",
    difficulty: str = "",
    sort: str = "newest",
    limit: int = 100,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    parameters: list[Any] = []
    if kind in {"uploaded", "generated"}:
        conditions.append("kind = ?")
        parameters.append(kind)
    if query.strip():
        conditions.append("(title LIKE ? OR description LIKE ? OR tags_json LIKE ?)")
        search = f"%{query.strip()[:120]}%"
        parameters.extend((search, search, search))
    for field, value in (
        ("muscle_group", muscle_group),
        ("category", category),
        ("difficulty", difficulty),
    ):
        if value.strip():
            conditions.append(f"{field} = ?")
            parameters.append(value.strip())
    order = "ASC" if sort == "oldest" else "DESC"
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    connection = _connect()
    try:
        rows = connection.execute(
            f"SELECT * FROM video_assets {where} ORDER BY created_at {order} LIMIT ?",
            (*parameters, max(1, min(int(limit), 200))),
        ).fetchall()
        return [
            asset
            for row in rows
            if (asset := _asset_from_row(row)) is not None
        ]
    finally:
        connection.close()


def delete_video_asset(video_id: str) -> bool:
    asset = get_video_asset(video_id)
    if asset is None:
        return False
    kind = str(asset["kind"])
    path = safe_asset_path(kind, str(asset["storage_filename"]))
    if path.exists():
        path.unlink()
    connection = _connect()
    try:
        if kind == "generated" and asset.get("source_job_id"):
            connection.execute(
                """
                UPDATE video_jobs
                SET status = 'failed', output_filename = NULL, saved_video_id = NULL,
                    error = 'The generated video was deleted from the local library.',
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    datetime.now().astimezone().isoformat(timespec="seconds"),
                    asset["source_job_id"],
                ),
            )
        connection.execute(
            "DELETE FROM video_assets WHERE id = ?",
            (video_id,),
        )
        connection.commit()
    finally:
        connection.close()
    return True


def delete_uploaded_video(video_id: str) -> bool:
    asset = get_video_asset(video_id)
    if asset is None:
        return False
    if asset["kind"] != "uploaded":
        raise ValueError("This video is not a personal upload.")
    return delete_video_asset(video_id)


def create_video_job(request_data: dict[str, Any], prompt: str) -> dict[str, Any]:
    job_id = uuid4().hex
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO video_jobs (
                id, provider, status, exercise_name, muscle_group, fitness_level,
                exercise_type, camera_angle, style, duration_seconds, aspect_ratio,
                resolution, prompt, created_at, updated_at
            ) VALUES (?, 'fal.ai', 'queued', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                request_data["exercise_name"],
                request_data["muscle_group"],
                request_data["fitness_level"],
                request_data["exercise_type"],
                request_data["camera_angle"],
                request_data["style"],
                request_data["duration_seconds"],
                request_data["aspect_ratio"],
                request_data["resolution"],
                prompt,
                now,
                now,
            ),
        )
        connection.commit()
    finally:
        connection.close()
    return get_video_job(job_id)  # type: ignore[return-value]


def update_video_job(job_id: str, **updates: Any) -> None:
    allowed = {
        "provider_job_id",
        "provider_status_url",
        "provider_result_url",
        "status",
        "queue_position",
        "error",
        "output_filename",
        "saved_video_id",
    }
    if not _ID_PATTERN.fullmatch(job_id) or not updates or not set(updates) <= allowed:
        raise ValueError("Invalid video job update.")
    if "status" in updates and updates["status"] not in {
        "queued",
        "processing",
        "completed",
        "failed",
    }:
        raise ValueError("Invalid video job state.")
    updates["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    assignments = ", ".join(f"{key} = ?" for key in updates)
    connection = _connect()
    try:
        cursor = connection.execute(
            f"UPDATE video_jobs SET {assignments} WHERE id = ?",
            (*updates.values(), job_id),
        )
        if cursor.rowcount != 1:
            raise LookupError("Video job not found.")
        connection.commit()
    finally:
        connection.close()


def _job_from_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def get_video_job(job_id: str) -> dict[str, Any] | None:
    if not _ID_PATTERN.fullmatch(job_id):
        return None
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT * FROM video_jobs WHERE id = ?", (job_id,)
        ).fetchone()
        return _job_from_row(row)
    finally:
        connection.close()


def list_video_jobs(limit: int = 50) -> list[dict[str, Any]]:
    connection = _connect()
    try:
        rows = connection.execute(
            "SELECT * FROM video_jobs ORDER BY created_at DESC LIMIT ?",
            (max(1, min(int(limit), 100)),),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def save_generated_video(job_id: str) -> dict[str, Any]:
    job = get_video_job(job_id)
    if job is None or job["status"] != "completed" or not job["output_filename"]:
        raise ValueError("This completed video is not available to save.")
    if job["saved_video_id"]:
        existing = get_video_asset(str(job["saved_video_id"]))
        if existing is not None:
            return existing
    storage_name = str(job["output_filename"])
    path = safe_asset_path("generated", storage_name)
    if not path.is_file():
        raise FileNotFoundError("The generated video file is missing.")
    video_id = uuid4().hex
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO video_assets (
                id, kind, title, description, muscle_group, category, difficulty,
                tags_json, original_filename, storage_filename, content_type,
                size_bytes, created_at, source_job_id
            ) VALUES (?, 'generated', ?, ?, ?, 'Exercise demonstration', ?, '[]',
                      ?, ?, 'video/mp4', ?, ?, ?)
            """,
            (
                video_id,
                f"{job['exercise_name']} · AI demo",
                "AI-generated exercise demonstration. Verify form with a qualified coach.",
                job["muscle_group"],
                job["fitness_level"],
                f"{job['exercise_name']}.mp4",
                storage_name,
                path.stat().st_size,
                now,
                job_id,
            ),
        )
        connection.execute(
            "UPDATE video_jobs SET saved_video_id = ?, updated_at = ? WHERE id = ?",
            (video_id, now, job_id),
        )
        connection.commit()
    finally:
        connection.close()
    asset = get_video_asset(video_id)
    if asset is None:
        raise RuntimeError("The generated video was saved, but its metadata is unavailable.")
    return asset

