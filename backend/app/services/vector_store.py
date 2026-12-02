
from functools import lru_cache
from typing import Any
from uuid import uuid4
import hashlib
import math
import re

import chromadb

from app.config import CHROMA_DIRECTORY

COLLECTION_NAME = "fitness_guide_chunks_hash_v1"
EMBEDDING_DIMENSIONS = 384


def _embed(texts: list[str]) -> list[list[float]]:
    embeddings = []

    for text in texts:
        vector = [0.0] * EMBEDDING_DIMENSIONS
        words = re.findall(r"\w+", text.lower())

        features = words + [
            f"{words[i]}_{words[i + 1]}"
            for i in range(len(words) - 1)
        ]

        for feature in features:
            digest = hashlib.sha256(feature.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        magnitude = math.sqrt(sum(value * value for value in vector))
        if magnitude:
            vector = [value / magnitude for value in vector]

        embeddings.append(vector)

    return embeddings


@lru_cache(maxsize=1)
def _collection() -> Any:
    client = chromadb.PersistentClient(path=str(CHROMA_DIRECTORY))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def index_document(
    document_id: str, filename: str, chunks: list[dict[str, object]]
) -> int:
    texts = [str(chunk["text"]) for chunk in chunks]
    embeddings = _embed(texts)

    ids = [
        f"{document_id}-{index}-{uuid4().hex[:8]}"
        for index in range(len(chunks))
    ]

    metadatas = [
        {
            "document_id": document_id,
            "filename": filename,
            **(
                {"page_number": int(chunk["page_number"])}
                if chunk.get("page_number") is not None
                else {}
            ),
            **(
                {"section": str(chunk["section"])}
                if chunk.get("section")
                else {}
            ),
        }
        for chunk in chunks
    ]

    _collection().add(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    return len(texts)


def delete_document(document_id: str) -> None:
    _collection().delete(where={"document_id": document_id})


def has_indexed_chunks() -> bool:
    return _collection().count() > 0


def retrieve_chunks(question: str, limit: int) -> list[dict[str, object]]:
    query_embedding = _embed([question])

    result = _collection().query(
        query_embeddings=query_embedding,
        n_results=limit,
        include=["documents", "metadatas", "distances"],
    )

    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]

    matches = []

    for text, metadata, distance in zip(documents, metadatas, distances):
        matches.append({
            "text": text,
            "metadata": metadata or {},
            "distance": float(distance),
        })

    return matches


def list_indexed_documents() -> list[dict[str, object]]:
    result = _collection().get(include=["metadatas"])
    document_chunks: dict[str, dict[str, object]] = {}

    for metadata in result.get("metadatas") or []:
        if not metadata:
            continue

        document_id = str(metadata.get("document_id", ""))
        if not document_id:
            continue

        item = document_chunks.setdefault(
            document_id,
            {
                "id": document_id,
                "filename": str(metadata.get("filename", "Unknown document")),
                "chunks": 0,
            },
        )

        item["chunks"] = int(item["chunks"]) + 1

    return sorted(
        document_chunks.values(),
        key=lambda item: str(item["filename"]).lower(),
    )
