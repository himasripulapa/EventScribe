"""Routes for downloadable CSV/XLSX templates, preview-import, and commit import."""

import io

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, get_owned_workshop
from app.models.user import User
from app.schemas.import_stats import (
    ImportEntityType,
    ImportPreviewResponse,
    ImportResultResponse,
    TemplateFormat,
)
from app.services.import_service import (
    build_template_bytes,
    commit_import,
    preview_import,
)

router = APIRouter(tags=["Import & Templates"])


@router.get(
    "/templates/{entity_type}",
    summary="Download a CSV or Excel import template",
)
def download_template(
    entity_type: ImportEntityType,
    format: TemplateFormat = Query(default="csv"),
) -> StreamingResponse:
    """Return a sample CSV or XLSX template for participants, feedback, speakers, or sessions."""
    content, media_type, filename = build_template_bytes(entity_type, format)
    return StreamingResponse(
        io.BytesIO(content),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/workshops/{workshop_id}/{entity_type}/preview-import",
    response_model=ImportPreviewResponse,
    summary="Validate a CSV/XLSX file without saving rows to the database",
)
async def preview_workshop_import(
    workshop_id: int,
    entity_type: ImportEntityType,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImportPreviewResponse:
    """Parse and validate an uploaded CSV/XLSX file and return row-level errors without persisting."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    return await preview_import(entity_type, workshop, file, db)


@router.post(
    "/workshops/{workshop_id}/{entity_type}/import",
    response_model=ImportResultResponse,
    summary="Import validated CSV/XLSX rows into an owned workshop",
)
async def import_workshop_data(
    workshop_id: int,
    entity_type: ImportEntityType,
    file: UploadFile = File(...),
    import_valid_only: bool = Query(
        default=False,
        description="When true, valid rows are imported and invalid rows are skipped.",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImportResultResponse:
    """Validate and persist rows from a CSV/XLSX file into the specified workshop."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    return await commit_import(
        entity_type,
        workshop,
        file,
        db,
        import_valid_only=import_valid_only,
    )
