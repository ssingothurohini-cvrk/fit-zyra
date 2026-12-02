import logging
from pathlib import PurePath

import requests

from app.config import GROQ_API_KEY, GROQ_STT_MODEL

logger = logging.getLogger(__name__)
GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


class TranscriptionServiceError(RuntimeError):
    pass


class MissingTranscriptionAPIKeyError(TranscriptionServiceError):
    pass


def transcribe_audio(filename: str, content_type: str, content: bytes) -> str:
    if not GROQ_API_KEY:
        raise MissingTranscriptionAPIKeyError(
            "The backend is missing GROQ_API_KEY. Add it to the project .env file."
        )

    safe_filename = PurePath(filename).name or "voice-question.wav"
    try:
        response = requests.post(
            GROQ_TRANSCRIPTION_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            files={"file": (safe_filename, content, content_type)},
            data={"model": GROQ_STT_MODEL, "response_format": "json"},
            timeout=90,
        )
        response.raise_for_status()
        transcription = response.json().get("text")
        if not isinstance(transcription, str) or not transcription.strip():
            raise TranscriptionServiceError(
                "No clear speech was detected. Try recording your question again."
            )
        return transcription.strip()
    except requests.Timeout as error:
        raise TranscriptionServiceError(
            "Audio transcription took too long. Try a shorter recording."
        ) from error
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else "unknown"
        logger.warning("Groq transcription API returned HTTP %s", status)
        raise TranscriptionServiceError(
            "The speech-to-text service could not process this recording."
        ) from error
    except requests.RequestException as error:
        logger.warning("Groq transcription request failed: %s", error)
        raise TranscriptionServiceError(
            "Could not connect to the speech-to-text service. Please try again."
        ) from error
    except (AttributeError, ValueError) as error:
        logger.exception("Unexpected Groq transcription response")
        raise TranscriptionServiceError(
            "The speech-to-text service returned an invalid response."
        ) from error
