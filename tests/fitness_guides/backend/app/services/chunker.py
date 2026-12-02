from app.config import CHUNK_OVERLAP_WORDS, CHUNK_SIZE_WORDS


def split_into_chunks(
    pages: list[dict[str, object]],
    chunk_size: int = CHUNK_SIZE_WORDS,
    overlap: int = CHUNK_OVERLAP_WORDS,
) -> list[dict[str, object]]:
    if chunk_size < 1 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Chunk overlap must be non-negative and smaller than chunk size.")

    chunks: list[dict[str, object]] = []
    step = chunk_size - overlap
    for page in pages:
        words = str(page["text"]).split()
        for start in range(0, len(words), step):
            part = words[start : start + chunk_size]
            if not part:
                continue
            chunk: dict[str, object] = {"text": " ".join(part)}
            if page.get("page_number") is not None:
                chunk["page_number"] = page["page_number"]
            if page.get("section"):
                chunk["section"] = str(page["section"])
            chunks.append(chunk)
            if start + chunk_size >= len(words):
                break
    return chunks
