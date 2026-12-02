from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_chat import router as chat_router
from app.api.routes_upload import router as upload_router
from app.api.routes_videos import router as videos_router

app = FastAPI(
    title="Fitzyra API",
    description="Document-grounded beginner fitness guidance with Zyra voice transcription.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(upload_router)
app.include_router(chat_router)
app.include_router(videos_router)
