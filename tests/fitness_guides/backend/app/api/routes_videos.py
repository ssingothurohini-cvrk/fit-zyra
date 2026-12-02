import logging
import re
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.config import (
    FAL_KEY,
    FAL_VIDEO_MODEL,
    MAX_VIDEO_STORAGE_BYTES,
    MAX_VIDEO_UPLOAD_BYTES,
)
from app.schemas import (
    VideoAssetResponse,
    VideoGenerationRequest,
    VideoJobResponse,
    VideoLimitsResponse,
)
from app.services.video_library import (
    VIDEO_CATEGORIES,
    add_uploaded_video,
    create_video_job,
    delete_video_asset,
    delete_uploaded_video,
    get_video_asset,
    get_video_job,
    init_video_store,
    list_video_assets,
    list_video_jobs,
    safe_asset_path,
    save_generated_video,
    update_video_job,
    video_storage_bytes,
)
from app.services.video_provider import (
    FalVideoProvider,
    ProviderJob,
    VideoProviderError,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["videos"])
ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
VIDEO_JOB_PROVIDER = "fal.ai"


def _ensure_store() -> None:
    try:
        init_video_store()
    except Exception as error:
        logger.exception("Could not initialize the video library.")
        raise HTTPException(
            status_code=500, detail="The video library could not be opened."
        ) from error


def _provider() -> FalVideoProvider:
    try:
        return FalVideoProvider(FAL_KEY, FAL_VIDEO_MODEL)
    except VideoProviderError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def _asset_response(asset: dict) -> VideoAssetResponse:
    return VideoAssetResponse(**asset)


def _job_response(job: dict) -> VideoJobResponse:
    return VideoJobResponse(**job)


def _compose_prompt(request: VideoGenerationRequest) -> str:
    prompt = (
        f"Create a {request.style.lower()} showing an adult demonstrating "
        f"{request.exercise_name} for the {request.muscle_group} muscle group. "
        f"This is a {request.exercise_type.lower()} exercise for a "
        f"{request.fitness_level.lower()} fitness level. Use a {request.camera_angle.lower()} "
        "camera view in a clean, uncluttered fitness setting. Show the complete movement "
        "at a controlled pace with clear body positioning and realistic equipment. "
        "Keep the demonstration educational and non-sensational; do not add captions, "
        "logos, or distracting visual effects."
    )
    custom_prompt = request.custom_prompt.strip()
    return f"{prompt} Additional direction: {custom_prompt}" if custom_prompt else prompt


def _submit_job(job: dict) -> dict:
    try:
        provider = _provider()
        submission = provider.submit(
            {
                "prompt": job["prompt"],
                "duration": f"{job['duration_seconds']}s",
                "aspect_ratio": job["aspect_ratio"],
                "resolution": job["resolution"],
                "generate_audio": False,
            }
        )
        update_video_job(
            job["id"],
            provider_job_id=submission.request_id,
            provider_status_url=submission.status_url,
            provider_result_url=submission.response_url,
            queue_position=submission.queue_position,
            status="queued",
            error=None,
        )
    except HTTPException as error:
        update_video_job(job["id"], status="failed", error=str(error.detail))
    except VideoProviderError as error:
        update_video_job(job["id"], status="failed", error=str(error))
    updated = get_video_job(job["id"])
    if updated is None:
        raise HTTPException(status_code=500, detail="The video job could not be loaded.")
    return updated


@router.get("/api/videos/limits", response_model=VideoLimitsResponse)
def get_video_limits() -> VideoLimitsResponse:
    _ensure_store()
    return VideoLimitsResponse(
        max_upload_bytes=MAX_VIDEO_UPLOAD_BYTES,
        max_storage_bytes=MAX_VIDEO_STORAGE_BYTES,
        generation_available=bool(FAL_KEY),
        generation_provider=VIDEO_JOB_PROVIDER,
        generation_model=FAL_VIDEO_MODEL,
    )


@router.get("/api/videos", response_model=list[VideoAssetResponse])
def get_videos(
    kind: Literal["uploaded", "generated"] | None = None,
    q: str = Query(default="", max_length=120),
    muscle_group: str = Query(default="", max_length=80),
    category: str = Query(default="", max_length=50),
    difficulty: str = Query(default="", max_length=30),
    sort: Literal["newest", "oldest"] = "newest",
) -> list[VideoAssetResponse]:
    _ensure_store()
    try:
        videos = list_video_assets(
            kind=kind,
            query=q,
            muscle_group=muscle_group,
            category=category,
            difficulty=difficulty,
            sort=sort,
        )
        return [_asset_response(video) for video in videos]
    except Exception as error:
        logger.exception("Could not list fitness videos.")
        raise HTTPException(status_code=500, detail="Could not load fitness videos.") from error


@router.post(
    "/api/videos/upload",
    response_model=VideoAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_video(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=120),
    description: str = Form(default="", max_length=1000),
    muscle_group: str = Form(default="", max_length=80),
    category: str = Form(default="Exercise demonstration", max_length=50),
    difficulty: str = Form(default="Beginner", max_length=30),
    tags: str = Form(default="", max_length=500),
) -> VideoAssetResponse:
    _ensure_store()
    if video_storage_bytes() >= MAX_VIDEO_STORAGE_BYTES:
        raise HTTPException(status_code=507, detail="The local video storage limit is full.")
    filename = file.filename or ""
    content = await file.read(MAX_VIDEO_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded video is empty.")
    if len(content) > MAX_VIDEO_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Video is too large. Maximum upload size is {MAX_VIDEO_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )
    try:
        if category not in VIDEO_CATEGORIES:
            raise ValueError("Choose a supported video category.")
        asset = add_uploaded_video(
            filename=filename,
            title=title,
            description=description,
            muscle_group=muscle_group,
            category=category,
            difficulty=difficulty,
            tags=[tag.strip() for tag in tags.split(",") if tag.strip()],
            content_type=file.content_type or "",
            content=content,
        )
        if video_storage_bytes() > MAX_VIDEO_STORAGE_BYTES:
            delete_uploaded_video(str(asset["id"]))
            raise HTTPException(
                status_code=507, detail="The local video storage limit is full."
            )
        return _asset_response(asset)
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not save uploaded video %s.", filename)
        raise HTTPException(status_code=500, detail="The video could not be saved.") from error


@router.get("/api/videos/{video_id}/stream")
def stream_video(video_id: str) -> FileResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=400, detail="Invalid video identifier.")
    asset = get_video_asset(video_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    path = safe_asset_path(str(asset["kind"]), str(asset["storage_filename"]))
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The stored video is unavailable.")
    return FileResponse(path, media_type=str(asset["content_type"]))


@router.get("/api/videos/{video_id}/download")
def download_video(video_id: str) -> FileResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=400, detail="Invalid video identifier.")
    asset = get_video_asset(video_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    path = safe_asset_path(str(asset["kind"]), str(asset["storage_filename"]))
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The stored video is unavailable.")
    return FileResponse(
        path,
        media_type=str(asset["content_type"]),
        filename=str(asset["original_filename"]),
    )


@router.delete("/api/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_video_asset(video_id: str) -> Response:
    _ensure_store()
    if not ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=400, detail="Invalid video identifier.")
    try:
        if not delete_video_asset(video_id):
            raise HTTPException(status_code=404, detail="Video not found.")
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not remove uploaded video %s.", video_id)
        raise HTTPException(status_code=500, detail="The video could not be removed.") from error


@router.post(
    "/api/video-jobs",
    response_model=VideoJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_video_generation_job(request: VideoGenerationRequest) -> VideoJobResponse:
    _ensure_store()
    if not FAL_KEY:
        raise HTTPException(
            status_code=503,
            detail="Video generation is not configured. Add FAL_KEY to the backend .env.",
        )
    prompt = _compose_prompt(request)
    try:
        job = create_video_job(request.model_dump(), prompt)
        return _job_response(_submit_job(job))
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Could not create an AI video generation job.")
        raise HTTPException(status_code=500, detail="The video job could not be created.") from error


@router.get("/api/video-jobs", response_model=list[VideoJobResponse])
def get_video_generation_jobs() -> list[VideoJobResponse]:
    _ensure_store()
    try:
        return [_job_response(job) for job in list_video_jobs()]
    except Exception as error:
        logger.exception("Could not list AI video jobs.")
        raise HTTPException(status_code=500, detail="Could not load video jobs.") from error


@router.get("/api/video-jobs/{job_id}", response_model=VideoJobResponse)
def refresh_video_generation_job(job_id: str) -> VideoJobResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid video job identifier.")
    job = get_video_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    if job["status"] in {"completed", "failed"}:
        return _job_response(job)
    if not job["provider_job_id"]:
        raise HTTPException(status_code=409, detail="The provider has not accepted this job.")
    try:
        provider = _provider()
        provider_job = ProviderJob(
            request_id=str(job["provider_job_id"]),
            status_url=str(job["provider_status_url"]),
            response_url=str(job["provider_result_url"]),
            queue_position=job["queue_position"],
        )
        remote_status = provider.get_status(provider_job)
        if remote_status.status in {"queued", "processing"}:
            update_video_job(
                job_id,
                status=remote_status.status,
                queue_position=remote_status.queue_position,
                error=None,
            )
        elif remote_status.status == "failed":
            update_video_job(
                job_id,
                status="failed",
                error=remote_status.error or "The provider could not generate this video.",
            )
        else:
            available_bytes = MAX_VIDEO_STORAGE_BYTES - video_storage_bytes()
            if available_bytes <= 0:
                update_video_job(
                    job_id,
                    status="failed",
                    error="The generated video is ready, but local video storage is full.",
                )
            else:
                video_url = provider.get_video_url(provider_job)
                filename = f"{uuid4().hex}.mp4"
                output_path = safe_asset_path("generated", filename)
                size = provider.download_video(
                    video_url, output_path, min(available_bytes, 1024 * 1024 * 1024)
                )
                if video_storage_bytes() > MAX_VIDEO_STORAGE_BYTES:
                    output_path.unlink(missing_ok=True)
                    raise VideoProviderError(
                        "The generated video exceeds the available local storage.",
                        status_code=507,
                    )
                if size <= 0:
                    output_path.unlink(missing_ok=True)
                    raise VideoProviderError("The provider returned an empty video.")
                update_video_job(
                    job_id,
                    status="completed",
                    queue_position=None,
                    output_filename=filename,
                    error=None,
                )
    except HTTPException:
        raise
    except VideoProviderError as error:
        update_video_job(job_id, status="failed", error=str(error))
    except Exception as error:
        logger.exception("Could not update AI video job %s.", job_id)
        raise HTTPException(status_code=502, detail="Could not refresh the video job.") from error
    updated = get_video_job(job_id)
    if updated is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    return _job_response(updated)


@router.get("/api/video-jobs/{job_id}/preview")
def preview_generated_video(job_id: str) -> FileResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid video job identifier.")
    job = get_video_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    if job["status"] != "completed" or not job["output_filename"]:
        raise HTTPException(status_code=409, detail="The generated video is not ready.")
    path = safe_asset_path("generated", str(job["output_filename"]))
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The generated video is unavailable.")
    return FileResponse(path, media_type="video/mp4")


@router.get("/api/video-jobs/{job_id}/download")
def download_generated_video(job_id: str) -> FileResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid video job identifier.")
    job = get_video_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    if job["status"] != "completed" or not job["output_filename"]:
        raise HTTPException(status_code=409, detail="The generated video is not ready.")
    path = safe_asset_path("generated", str(job["output_filename"]))
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The generated video is unavailable.")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"{re.sub(r'[^A-Za-z0-9._-]+', '_', str(job['exercise_name'])).strip('._') or 'exercise'}.mp4",
    )


@router.post(
    "/api/video-jobs/{job_id}/save",
    response_model=VideoAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_video_generation_result(job_id: str) -> VideoAssetResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid video job identifier.")
    try:
        return _asset_response(save_generated_video(job_id))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not save AI video job %s to the library.", job_id)
        raise HTTPException(status_code=500, detail="The generated video could not be saved.") from error


@router.post("/api/video-jobs/{job_id}/retry", response_model=VideoJobResponse)
def retry_video_generation_job(job_id: str) -> VideoJobResponse:
    _ensure_store()
    if not ID_PATTERN.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid video job identifier.")
    if not FAL_KEY:
        raise HTTPException(
            status_code=503,
            detail="Video generation is not configured. Add FAL_KEY to the backend .env.",
        )
    previous = get_video_job(job_id)
    if previous is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    if previous["status"] != "failed":
        raise HTTPException(status_code=409, detail="Only failed video jobs can be retried.")
    request_data = {
        key: previous[key]
        for key in (
            "exercise_name",
            "muscle_group",
            "fitness_level",
            "exercise_type",
            "camera_angle",
            "style",
            "duration_seconds",
            "aspect_ratio",
            "resolution",
        )
    }
    try:
        new_job = create_video_job(request_data, str(previous["prompt"]))
        return _job_response(_submit_job(new_job))
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Could not retry AI video job %s.", job_id)
        raise HTTPException(status_code=500, detail="The video job could not be retried.") from error
