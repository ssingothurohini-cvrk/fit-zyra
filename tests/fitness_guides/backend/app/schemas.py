from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_CHAT_HISTORY_TURNS = 8
MAX_CHAT_HISTORY_CHARS = 32_000


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_CHAT_HISTORY_CHARS)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(
        default_factory=list, max_length=MAX_CHAT_HISTORY_TURNS
    )
    mode: Literal["coach", "documents"] = "documents"

    @model_validator(mode="after")
    def validate_history_size(self) -> "ChatRequest":
        if sum(len(turn.content) for turn in self.history) > MAX_CHAT_HISTORY_CHARS:
            raise ValueError(
                f"Conversation history cannot exceed {MAX_CHAT_HISTORY_CHARS} characters."
            )
        return self


class SourceReference(BaseModel):
    filename: str
    page_number: Optional[int] = None
    section: Optional[str] = None
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
    insufficient_context: bool = False


class TranscriptionResponse(BaseModel):
    text: str


class DocumentInfo(BaseModel):
    id: str
    filename: str
    chunks: int


class DocumentPreviewSection(BaseModel):
    page_number: Optional[int] = None
    section: Optional[str] = None
    text: str


class DocumentPreview(BaseModel):
    filename: str
    sections: list[DocumentPreviewSection]


class UploadResponse(BaseModel):
    message: str
    document_id: str
    filename: str
    chunks: int


class VideoGenerationRequest(BaseModel):
    exercise_name: str = Field(min_length=1, max_length=120)
    muscle_group: str = Field(min_length=1, max_length=80)
    fitness_level: Literal["Beginner", "Intermediate", "Advanced"]
    exercise_type: Literal["Strength", "Bodyweight", "Cardio", "Mobility", "Flexibility"]
    camera_angle: Literal["Front view", "Side view", "Three-quarter view", "Close-up"]
    style: Literal["Realistic gym demo", "Clean instructional", "3D anatomy animation"]
    duration_seconds: Literal[4, 6, 8] = 8
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    resolution: Literal["720p", "1080p"] = "720p"
    custom_prompt: str = Field(default="", max_length=500)

    @field_validator("exercise_name", "muscle_group", "custom_prompt")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def require_exercise_name(self) -> "VideoGenerationRequest":
        if not self.exercise_name or not self.muscle_group:
            raise ValueError("Exercise name and muscle group are required.")
        return self


class VideoAssetResponse(BaseModel):
    id: str
    kind: Literal["uploaded", "generated"]
    title: str
    description: str
    muscle_group: str
    category: str
    difficulty: str
    tags: list[str]
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: str
    source_job_id: Optional[str] = None


class VideoJobResponse(BaseModel):
    id: str
    provider: str
    provider_job_id: Optional[str] = None
    status: Literal["queued", "processing", "completed", "failed"]
    queue_position: Optional[int] = None
    exercise_name: str
    muscle_group: str
    fitness_level: str
    exercise_type: str
    camera_angle: str
    style: str
    duration_seconds: int
    aspect_ratio: str
    resolution: str
    prompt: str
    error: Optional[str] = None
    saved_video_id: Optional[str] = None
    created_at: str
    updated_at: str


class VideoLimitsResponse(BaseModel):
    max_upload_bytes: int
    max_storage_bytes: int
    generation_available: bool
    generation_provider: str
    generation_model: str
