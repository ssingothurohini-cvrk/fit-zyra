# FitZyra — Your AI Fitness Companion

FitZyra is a local-first fitness platform built on the existing Streamlit and FastAPI project. Its AI coach answers from uploaded fitness documents using Sentence Transformers, persistent ChromaDB, and Groq; it also supports browser speech recognition, optional Groq transcription fallback, and spoken replies.

The app includes a workout planner and live session tracker, exercise library and favorites, an interactive front/back anatomy map with 23 muscle profiles, local fitness journal, progress dashboard with optional user-entered body measurements and weight trends, hydration/challenge trackers, recovery guidance, equipment guide, document preview, and a local meal/macro log. The Exercise Library can filter by difficulty.

The **AI Video Studio** submits real asynchronous video jobs to fal.ai (default model `fal-ai/veo3.1`); it does not fabricate generated videos. You can refresh queued jobs, preview completed files, retry failed jobs with explicit confirmation, and save completed videos separately from personal uploads. **My Fitness Videos** accepts MP4, MOV, and WebM files, validates their type and size, and stores media outside SQLite. Local metadata and existing fitness progress share the ignored `fitness_data.sqlite3` database. Video media is stored under the ignored `fitness_videos/` directory.

The Groq key is read by the backend only. It is never loaded by the Streamlit app or sent from the browser. The form analyzer uses MediaPipe Pose Landmarker in the browser: camera frames and landmarks are not saved or sent to the backend. The pose library/model is downloaded by the browser from the documented public MediaPipe hosts when the user consents and starts the camera.

Zyra AI offers two conversation modes: general fitness coaching through Groq, and document Q&A grounded only in indexed PDF/TXT guides. The API defaults to document mode for compatibility with existing clients.

## Requirements

- Python 3.11 recommended (use the versioned launcher shown below)
- A Groq API key
- Internet access for the first download of the Sentence Transformers model
- Browser internet access for the optional MediaPipe pose model

## Install (Windows PowerShell)

Run these commands from the `fitness-chatbot` project directory:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python -m pip install -r frontend\requirements.txt
```

Use Python 3.11 for the backend dependencies; some backend dependencies may not yet provide wheels for newer Python releases.

Create `.env` if needed and add your Groq key and, optionally, a fal.ai key:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the root `.env` file and set `GROQ_API_KEY` to your own Groq API key. To enable video generation, set `FAL_KEY` to a fal.ai API key. Keep keys in this backend-only file; `.env` is git-ignored, and the Streamlit frontend never reads or displays provider credentials. `.env.example` contains placeholders, not credentials.

## Run

Open two VS Code terminals in the `fitness-chatbot` directory and activate the environment in both.

**Terminal 1 — FastAPI backend:**

```powershell
python -m uvicorn app.main:app --app-dir backend --reload
```

**Terminal 2 — Streamlit frontend:**

```powershell
python -m streamlit run frontend\app.py
```

Open the Streamlit URL shown in the second terminal (normally http://localhost:8501). The API health check is http://localhost:8000/health and API documentation is http://localhost:8000/docs.

## Use

1. Open **AI Documents** and upload a PDF or UTF-8 TXT fitness guide (maximum 10 MB).
2. Wait for the text extraction and indexing confirmation.
3. Ask a question in **AI Coach – Zyra**. The assistant uses up to four relevant document chunks and shows source filename plus page or section where available. Follow-up turns are passed as conversational context, not as evidence.
4. Open **Workout Planner** to create a template, then use **Live Workout** to track exercises, sets, reps, elapsed time, and rests.
5. Journal, workout history, favorites, water entries, challenge check-ins, meal logs, and optional body measurements are saved locally. The dashboard calculates BMI only from entered height and weight; it is an educational estimate, not medical advice. Nutrition macro values are user-entered estimates. Camera analysis requires explicit consent and processes frames in the browser.
6. Remove indexed documents from **AI Documents** or clear the chat from **Chat History**. Removing a document also deletes its stored upload and index entries.
7. Choose **Black & Gold** or **Navy & Electric Blue** in **Settings**; the selection is stored in the existing local settings table. Use **AI Video Studio** for provider-backed generation and **My Fitness Videos** for local uploads and saved AI demos.

Uploaded documents are stored under `fitness_guides/`; persistent ChromaDB data is stored under `chroma_data/`; local progress and video metadata are stored in `fitness_data.sqlite3`; video files are stored under `fitness_videos/`. These are git-ignored. The app has no account-level authentication: run it only on a trusted local machine and do not expose its Streamlit or FastAPI ports to an untrusted network. Personal uploads are not sent to fal.ai; video prompts and generation settings are sent only when generation is explicitly submitted. Review the provider's current billing and data-handling terms before use. AI-generated exercise demonstrations may show inaccurate form and are not coaching or medical advice.

## API

- `GET /health`
- `POST /api/documents/upload` — multipart field `file`
- `GET /api/documents`
- `GET /api/documents/{document_id}/preview` — bounded text preview
- `DELETE /api/documents/{document_id}`
- `POST /api/chat` — JSON body `{"question": "...", "history": [], "mode": "coach"}`; use `"mode": "documents"` for the existing RAG flow. Omitting mode preserves document Q&A; up to 8 history turns (32,000 combined history characters) are accepted, while the current question remains limited to 2,000 characters. The frontend keeps the newest complete turns within that history budget.
- `POST /api/chat/transcribe` — multipart audio field `file` (maximum 20 MB)
- `GET /api/videos/limits` — configured upload/storage limits and provider availability (never returns secrets)
- `GET /api/videos` — filtered personal and saved-video metadata
- `POST /api/videos/upload` — validated local video upload plus title and metadata
- `GET /api/videos/{video_id}/stream` and `/download` — local video playback/download
- `DELETE /api/videos/{video_id}` — removes a local library video; deleting a saved AI demo also removes its local job output
- `POST /api/video-jobs` — submit an asynchronous generation job
- `GET /api/video-jobs` and `/api/video-jobs/{job_id}` — list jobs and explicitly refresh a provider job status
- `GET /api/video-jobs/{job_id}/preview` and `/download` — serve completed output from local storage
- `POST /api/video-jobs/{job_id}/save` — add a completed generated video to the saved-video library
- `POST /api/video-jobs/{job_id}/retry` — explicitly resubmit a failed generation

## Configuration

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | unset | Required backend-only Groq API key |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq chat completion model |
| `GROQ_STT_MODEL` | `whisper-large-v3-turbo` | Groq speech-to-text model for recorded-audio fallback |
| `FAL_KEY` | unset | Optional backend-only fal.ai key; required for real video generation |
| `FAL_VIDEO_MODEL` | `fal-ai/veo3.1` | fal.ai queue model identifier |
| `MAX_UPLOAD_SIZE_MB` | `10` | Maximum document size |
| `MAX_AUDIO_UPLOAD_SIZE_MB` | `20` | Maximum recorded-audio size |
| `MAX_VIDEO_UPLOAD_MB` | `100` | Maximum local video upload size |
| `MAX_VIDEO_STORAGE_MB` | `2048` | Maximum combined local video storage |
| `CHUNK_SIZE_WORDS` | `220` | Target words per chunk |
| `CHUNK_OVERLAP_WORDS` | `40` | Overlap between chunks |
| `TOP_K` | `4` | Maximum passages retrieved |
| `SIMILARITY_DISTANCE_THRESHOLD` | `1.35` | Maximum cosine distance considered relevant |

To use a non-default backend URL, set `BACKEND_API_URL` in the environment where Streamlit is launched. The frontend client does not load `.env` and does not access `GROQ_API_KEY`.
