import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _positive_float(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()
FAL_KEY = os.getenv("FAL_KEY", "").strip()
FAL_VIDEO_MODEL = os.getenv("FAL_VIDEO_MODEL", "fal-ai/veo3.1").strip()
MAX_UPLOAD_SIZE_BYTES = _positive_int("MAX_UPLOAD_SIZE_MB", 10) * 1024 * 1024
MAX_AUDIO_UPLOAD_SIZE_BYTES = (
    _positive_int("MAX_AUDIO_UPLOAD_SIZE_MB", 20) * 1024 * 1024
)
MAX_VIDEO_UPLOAD_BYTES = _positive_int("MAX_VIDEO_UPLOAD_MB", 100) * 1024 * 1024
MAX_VIDEO_STORAGE_BYTES = _positive_int("MAX_VIDEO_STORAGE_MB", 2048) * 1024 * 1024
CHUNK_SIZE_WORDS = _positive_int("CHUNK_SIZE_WORDS", 220)
CHUNK_OVERLAP_WORDS = _positive_int("CHUNK_OVERLAP_WORDS", 40)
if CHUNK_OVERLAP_WORDS >= CHUNK_SIZE_WORDS:
    raise ValueError("CHUNK_OVERLAP_WORDS must be smaller than CHUNK_SIZE_WORDS")
TOP_K = _positive_int("TOP_K", 4)
SIMILARITY_DISTANCE_THRESHOLD = _positive_float(
    "SIMILARITY_DISTANCE_THRESHOLD", 1.35
)
UPLOAD_DIRECTORY = PROJECT_ROOT / "fitness_guides"
CHROMA_DIRECTORY = PROJECT_ROOT / "chroma_data"
VIDEO_DIRECTORY = PROJECT_ROOT / "fitness_videos"
VIDEO_UPLOAD_DIRECTORY = VIDEO_DIRECTORY / "uploads"
VIDEO_GENERATED_DIRECTORY = VIDEO_DIRECTORY / "generated"
