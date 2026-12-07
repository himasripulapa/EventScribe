"""Document upload validation (extension, magic bytes, 5 MB limit), filename sanitization, and text extraction."""

import io
from pathlib import Path
import re
from typing import Tuple

import docx
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.core.config import get_settings
from app.core.text_utils import strip_control_chars

ALLOWED_DOC_EXTENSIONS = {".pdf", ".docx", ".txt"}
ALLOWED_CONTENT_TYPES = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".txt": {"text/plain", "text/markdown", "application/octet-stream"},
}

BINARY_SIGNATURES = (
    b"%PDF-",
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"\x89PNG",
    b"\xff\xd8\xff",
    b"GIF87a",
    b"GIF89a",
    b"MZ",
    b"\x7fELF",
)

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_filename: str, expected_ext: str = "") -> str:
    """Strip path traversal components and unsafe characters from an uploaded filename."""
    base = Path(raw_filename or "document").name
    stem = Path(base).stem
    ext = Path(base).suffix.lower() or expected_ext

    safe_stem = _SAFE_FILENAME_RE.sub("_", stem).strip("._-")
    if not safe_stem:
        safe_stem = "document"
    safe_stem = safe_stem[:150]
    return f"{safe_stem}{ext}"


def _extract_pdf_text(raw_bytes: bytes) -> str:
    if not raw_bytes[:1024].lstrip().startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match PDF magic bytes (%PDF-).",
        )
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
        if reader.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Encrypted PDF files are not supported.",
            )
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to extract text from PDF file; it may be corrupted.",
        ) from exc


def _extract_docx_text(raw_bytes: bytes) -> str:
    if not raw_bytes.startswith(b"PK\x03\x04"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match DOCX (ZIP) magic bytes.",
        )
    try:
        document = docx.Document(io.BytesIO(raw_bytes))
        parts = [p.text for p in document.paragraphs if p.text and p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()
                )
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to extract text from DOCX file; it may be corrupted.",
        ) from exc


def _extract_txt_text(raw_bytes: bytes) -> str:
    if b"\x00" in raw_bytes or any(raw_bytes.startswith(sig) for sig in BINARY_SIGNATURES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded .txt file appears to contain binary data rather than plain text.",
        )
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Text file must be valid UTF-8 encoded.",
        ) from exc


async def validate_and_extract_document(file: UploadFile) -> Tuple[str, str, int, str]:
    """
    Validate document extension, MIME type, size (<= 5 MB), magic bytes, and extract text.

    Returns (sanitized_filename, content_type, file_size_bytes, extracted_text).
    """
    settings = get_settings()
    raw_name = file.filename or ""
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported document type. Only .pdf, .docx, and .txt files are allowed.",
        )

    content_type = (file.content_type or "application/octet-stream").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES[ext]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type '{content_type}' for '{ext}' file.",
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    raw_bytes = await file.read(max_bytes + 1)
    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )

    extractors = {
        ".pdf": _extract_pdf_text,
        ".docx": _extract_docx_text,
        ".txt": _extract_txt_text,
    }
    raw_text = extractors[ext](raw_bytes)
    cleaned_text = strip_control_chars(raw_text)
    if not cleaned_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Uploaded file contains no extractable text.",
        )

    safe_name = sanitize_filename(raw_name, expected_ext=ext)
    return safe_name, content_type or "application/octet-stream", len(raw_bytes), cleaned_text
