import re

import pymupdf


class DocumentParseError(ValueError):
    pass


def _section_heading(line: str) -> str | None:
    stripped = line.strip()
    if not stripped:
        return None
    if re.match(r"^#{1,6}\s+\S", stripped):
        return re.sub(r"^#{1,6}\s*", "", stripped).strip()
    if re.match(r"^(section|chapter)\s+\d+\b", stripped, re.IGNORECASE):
        return stripped.rstrip(":")
    if len(stripped) <= 80 and len(stripped.split()) <= 10:
        if stripped.endswith(":"):
            return stripped[:-1].strip()
        if stripped.isupper() and any(character.isalpha() for character in stripped):
            return stripped.title()
        if stripped.istitle() and stripped[-1] not in ".!?":
            return stripped
    return None


def _split_text_sections(text: str) -> list[dict[str, object]]:
    sections: list[dict[str, object]] = []
    current_title: str | None = None
    current_lines: list[str] = []

    def add_section() -> None:
        section_text = "\n".join(current_lines).strip()
        if section_text:
            section: dict[str, object] = {
                "text": section_text,
                "page_number": None,
            }
            if current_title:
                section["section"] = current_title
            sections.append(section)

    for line in text.splitlines():
        heading = _section_heading(line)
        if heading:
            add_section()
            current_lines.clear()
            current_title = heading
        else:
            current_lines.append(line)
    add_section()

    if sections:
        return sections
    return [{"text": text.strip(), "page_number": None}]


def extract_document_text(filename: str, content: bytes) -> list[dict[str, object]]:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "pdf":
        try:
            with pymupdf.open(stream=content, filetype="pdf") as document:
                pages = [
                    {"text": page.get_text("text").strip(), "page_number": index + 1}
                    for index, page in enumerate(document)
                ]
        except (pymupdf.FileDataError, RuntimeError, ValueError) as error:
            raise DocumentParseError("The PDF could not be read. Check that it is a valid, unencrypted PDF.") from error
        pages = [page for page in pages if page["text"]]
        if not pages:
            raise DocumentParseError("The PDF contains no extractable text.")
        return pages

    if extension == "txt":
        try:
            text = content.decode("utf-8-sig").strip()
        except UnicodeDecodeError as error:
            raise DocumentParseError("TXT files must use UTF-8 text encoding.") from error
        if not text:
            raise DocumentParseError("The TXT file is empty.")
        return _split_text_sections(text)

    raise DocumentParseError("Only PDF and TXT documents are supported.")
