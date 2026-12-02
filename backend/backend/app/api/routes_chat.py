import logging

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.config import MAX_AUDIO_UPLOAD_SIZE_BYTES
from app.schemas import ChatRequest, ChatResponse, TranscriptionResponse
from app.services.rag import (
    MissingGroqAPIKeyError,
    GroqServiceError,
    answer_coaching_question,
    answer_question,
)
from app.services.transcription import (
    MissingTranscriptionAPIKeyError,
    TranscriptionServiceError,
    transcribe_audio,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])
AUDIO_EXTENSIONS = {".aac", ".flac", ".m4a", ".mp3", ".mp4", ".mpeg", ".ogg", ".wav", ".webm"}


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_voice_question(file: UploadFile = File(...)) -> TranscriptionResponse:
    filename = file.filename or ""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Use a supported audio recording such as WAV, WebM, MP3 or M4A.",
        )
    content = await file.read(MAX_AUDIO_UPLOAD_SIZE_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The audio recording is empty.")
    if len(content) > MAX_AUDIO_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Audio recording is too large. Maximum size is {MAX_AUDIO_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    content_type = file.content_type or "application/octet-stream"
    try:
        text = await run_in_threadpool(
            transcribe_audio, filename, content_type, content
        )
        return TranscriptionResponse(text=text)
    except MissingTranscriptionAPIKeyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except TranscriptionServiceError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.post("", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Please enter a question.")
    try:
        if request.mode == "coach":
            return answer_coaching_question(question, request.history)
        return answer_question(question, request.history)
    except MissingGroqAPIKeyError as error:
        logger.error("Chat request failed (exception_type=%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GroqServiceError as error:
        logger.warning("Chat request failed (exception_type=%s)", type(error).__name__)
        raise HTTPException(status_code=502, detail=str(error)) from error
    except Exception as error:
        logger.error("Unexpected chat request failure (exception_type=%s)", type(error).__name__)
        raise HTTPException(status_code=500, detail="Could not process the question. Please try again.") from error
