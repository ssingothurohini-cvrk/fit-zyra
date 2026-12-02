import logging
import re
from uuid import uuid4

from fastapi.concurrency import run_in_threadpool
from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status

from app.config import MAX_UPLOAD_SIZE_BYTES, UPLOAD_DIRECTORY
from app.schemas import DocumentInfo, DocumentPreview, DocumentPreviewSection, UploadResponse
from app.services.chunker import split_into_chunks
from app.services.parser import DocumentParseError, extract_document_text
from app.services.vector_store import (
    delete_document,
    index_document,
    list_indexed_documents,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])
ALLOWED_EXTENSIONS = {"pdf", "txt"}
DOCUMENT_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


def _safe_storage_name(filename: str, document_id: str, extension: str) -> str:
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename.rsplit(".", 1)[0]).strip("._")
    safe_name = safe_name[:80] or "fitness-guide"
    return f"{document_id}_{safe_name}.{extension}"


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...)) -> UploadResponse:
    original_name = file.filename or ""
    extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only PDF and TXT files can be uploaded.")

    content = await file.read(MAX_UPLOAD_SIZE_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File is too large. Maximum upload size is {MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB.",
        )
    if extension == "pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")

    try:
        pages = extract_document_text(original_name, content)
        chunks = split_into_chunks(pages)
    except DocumentParseError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=500, detail="Document chunking is misconfigured.") from error
    if not chunks:
        raise HTTPException(status_code=400, detail="No readable text was found in the document.")

    document_id = uuid4().hex
    UPLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)
    stored_path = UPLOAD_DIRECTORY / _safe_storage_name(original_name, document_id, extension)
    try:
        count = await run_in_threadpool(
            index_document, document_id, original_name, chunks
        )
        await run_in_threadpool(stored_path.write_bytes, content)
    except Exception as error:
        try:
            await run_in_threadpool(delete_document, document_id)
        except Exception:
            logger.exception("Could not roll back failed document indexing for %s", document_id)
        if stored_path.exists():
            try:
                stored_path.unlink()
            except OSError:
                logger.exception("Could not remove partial upload %s", stored_path.name)
        logger.exception("Document upload/indexing failed for %s", original_name)
        raise HTTPException(
            status_code=500,
            detail="The document could not be indexed. Please try again.",
        ) from error

    return UploadResponse(
        message="Document uploaded and indexed successfully.",
        document_id=document_id,
        filename=original_name,
        chunks=count,
    )


@router.get("", response_model=list[DocumentInfo])
def get_documents() -> list[DocumentInfo]:
    try:
        return [DocumentInfo(**document) for document in list_indexed_documents()]
    except Exception as error:
        logger.exception("Could not list indexed documents")
        raise HTTPException(status_code=500, detail="Could not load indexed documents.") from error


@router.get("/{document_id}/preview", response_model=DocumentPreview)
def preview_document(document_id: str) -> DocumentPreview:
    if not DOCUMENT_ID_PATTERN.fullmatch(document_id):
        raise HTTPException(status_code=400, detail="Invalid document identifier.")
    try:
        documents = list_indexed_documents()
        document = next(
            (item for item in documents if item["id"] == document_id), None
        )
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        stored_path = next(UPLOAD_DIRECTORY.glob(f"{document_id}_*"), None)
        if stored_path is None or not stored_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="The stored document preview is unavailable.",
            )
        sections = extract_document_text(stored_path.name, stored_path.read_bytes())
        remaining = 6000
        preview_sections = []
        for section in sections[:8]:
            text = str(section["text"])[: min(1200, remaining)]
            if not text:
                break
            preview_sections.append(
                DocumentPreviewSection(
                    page_number=section.get("page_number"),
                    section=section.get("section"),
                    text=text,
                )
            )
            remaining -= len(text)
            if remaining <= 0:
                break
        return DocumentPreview(
            filename=str(document["filename"]),
            sections=preview_sections,
        )
    except HTTPException:
        raise
    except DocumentParseError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not preview indexed document %s", document_id)
        raise HTTPException(status_code=500, detail="Could not preview this document.") from error


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_document(document_id: str) -> Response:
    if not DOCUMENT_ID_PATTERN.fullmatch(document_id):
        raise HTTPException(status_code=400, detail="Invalid document identifier.")

    try:
        documents = list_indexed_documents()
        if not any(document["id"] == document_id for document in documents):
            raise HTTPException(status_code=404, detail="Document not found.")
        delete_document(document_id)
        for stored_path in UPLOAD_DIRECTORY.glob(f"{document_id}_*"):
            if stored_path.is_file():
                try:
                    stored_path.unlink()
                except OSError as error:
                    logger.exception(
                        "Document %s was removed from the index but its stored upload could not be deleted",
                        document_id,
                    )
                    raise HTTPException(
                        status_code=500,
                        detail="The document was removed from the index, but its stored file could not be deleted.",
                    ) from error
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Could not remove indexed document %s", document_id)
        raise HTTPException(status_code=500, detail="Could not remove the document.") from error

    return Response(status_code=status.HTTP_204_NO_CONTENT)
