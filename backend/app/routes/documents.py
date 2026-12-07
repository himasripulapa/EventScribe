"""CRUD routes for UploadedDocuments (PDF, DOCX, TXT extraction)."""

from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_owned_workshop
from app.models.document import UploadedDocument
from app.models.user import User
from app.schemas.document import UploadedDocumentResponse, UploadedDocumentUpdate
from app.services.extraction_service import (
    sanitize_filename,
    validate_and_extract_document,
)

router = APIRouter(prefix="/workshops/{workshop_id}/documents", tags=["Documents"])


def _get_workshop_document(
    workshop_id: int,
    doc_id: int,
    current_user: User,
    db: Session,
) -> UploadedDocument:
    workshop = get_owned_workshop(workshop_id, current_user, db)
    doc = (
        db.query(UploadedDocument)
        .filter(
            UploadedDocument.id == doc_id,
            UploadedDocument.workshop_id == workshop.id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {doc_id} not found in workshop {workshop_id}.",
        )
    return doc


@router.get(
    "",
    response_model=List[UploadedDocumentResponse],
    summary="List uploaded documents for an owned workshop",
)
def list_documents(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[UploadedDocumentResponse]:
    """Return all extracted documents attached to an owned workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    docs = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.workshop_id == workshop.id)
        .order_by(UploadedDocument.uploaded_at.desc(), UploadedDocument.id.desc())
        .all()
    )
    return [UploadedDocumentResponse.model_validate(d) for d in docs]


@router.post(
    "",
    response_model=UploadedDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and extract text from a PDF, DOCX, or TXT file",
)
async def upload_document(
    workshop_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadedDocumentResponse:
    """Validate file extension, MIME type, magic bytes, and size (<=5 MB), extract text, and save."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    safe_name, content_type, size_bytes, extracted_text = await validate_and_extract_document(
        file
    )

    doc = UploadedDocument(
        workshop_id=workshop.id,
        original_filename=safe_name,
        content_type=content_type,
        file_size_bytes=size_bytes,
        extracted_text=extracted_text,
        char_count=len(extracted_text),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return UploadedDocumentResponse.model_validate(doc)


@router.get(
    "/{doc_id}",
    response_model=UploadedDocumentResponse,
    summary="Get a single uploaded document in an owned workshop",
)
def get_document(
    workshop_id: int,
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadedDocumentResponse:
    """Retrieve a single uploaded document and its extracted text."""
    doc = _get_workshop_document(workshop_id, doc_id, current_user, db)
    return UploadedDocumentResponse.model_validate(doc)


@router.put(
    "/{doc_id}",
    response_model=UploadedDocumentResponse,
    summary="Update metadata or extracted text of an uploaded document",
)
def update_document(
    workshop_id: int,
    doc_id: int,
    payload: UploadedDocumentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadedDocumentResponse:
    """Update filename (sanitized) or extracted text of an uploaded document."""
    doc = _get_workshop_document(workshop_id, doc_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)

    if "original_filename" in updates and updates["original_filename"] is not None:
        ext = Path(doc.original_filename).suffix.lower()
        doc.original_filename = sanitize_filename(updates["original_filename"], expected_ext=ext)
    if "extracted_text" in updates and updates["extracted_text"] is not None:
        doc.extracted_text = updates["extracted_text"]
        doc.char_count = len(doc.extracted_text)

    db.commit()
    db.refresh(doc)
    return UploadedDocumentResponse.model_validate(doc)


@router.delete(
    "/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an uploaded document from an owned workshop",
)
def delete_document(
    workshop_id: int,
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an uploaded document."""
    doc = _get_workshop_document(workshop_id, doc_id, current_user, db)
    db.delete(doc)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
