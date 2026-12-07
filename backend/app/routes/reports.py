"""Routes for versioned Report generation, editing, deletion, and section regeneration."""

import io
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.ai.groq_client import (
    GroqClient,
    GroqConfigurationError,
    GroqMalformedResponseError,
    GroqUnavailableError,
    get_groq_client,
)
from app.ai.prompts import (
    ALL_REPORT_SECTION_KEYS,
    build_full_report_messages,
    build_prompt_context,
    build_section_regenerate_messages,
    validate_full_report_sections,
    validate_single_section_response,
)
from app.core.database import get_db
from app.core.rate_limit import build_rate_limit_dependency
from app.core.security import get_current_user, get_owned_workshop
from app.models.document import UploadedDocument
from app.models.feedback import Feedback
from app.models.report import Report
from app.models.session import Session as WorkshopSession
from app.models.speaker import Speaker
from app.models.user import User
from app.models.workshop import Workshop
from app.schemas.report import (
    ReportGenerateRequest,
    ReportResponse,
    ReportSectionRegenerateRequest,
    ReportUpdateRequest,
)
from app.services.extraction_service import sanitize_filename
from app.services.report_builder import build_docx_report_bytes, build_pdf_report_bytes
from app.services.stats_service import compute_workshop_stats

router = APIRouter(tags=["Reports"])

report_generation_rate_limit = build_rate_limit_dependency(
    scope="report_generation",
    max_requests_attr="RATE_LIMIT_REPORT_GEN_MAX",
    window_seconds_attr="RATE_LIMIT_REPORT_GEN_WINDOW_SECONDS",
)


def get_owned_report(report_id: int, current_user: User, db: Session) -> Report:
    """Fetch a report owned by current_user (via its workshop), returning 404 otherwise."""
    report = (
        db.query(Report)
        .join(Workshop, Report.workshop_id == Workshop.id)
        .filter(Report.id == report_id, Workshop.owner_id == current_user.id)
        .first()
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found.",
        )
    return report


def _load_workshop_ai_inputs(workshop: Workshop, db: Session):
    """Load speakers, schedule sessions, anonymized feedback rows, and uploaded documents."""
    speakers = (
        db.query(Speaker)
        .filter(Speaker.workshop_id == workshop.id)
        .order_by(Speaker.id.asc())
        .all()
    )
    sessions = (
        db.query(WorkshopSession)
        .options(joinedload(WorkshopSession.speaker))
        .filter(WorkshopSession.workshop_id == workshop.id)
        .order_by(
            WorkshopSession.sort_order.asc(),
            WorkshopSession.start_time.asc(),
            WorkshopSession.id.asc(),
        )
        .all()
    )
    feedback_rows = (
        db.query(Feedback)
        .filter(Feedback.workshop_id == workshop.id)
        .order_by(Feedback.submitted_at.asc(), Feedback.id.asc())
        .all()
    )
    documents = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.workshop_id == workshop.id)
        .order_by(UploadedDocument.uploaded_at.asc(), UploadedDocument.id.asc())
        .all()
    )
    return speakers, sessions, feedback_rows, documents


def _call_groq_for_full_report(
    groq_client: GroqClient,
    workshop: Workshop,
    db: Session,
):
    """Compute fresh stats, build sanitized prompt context, and invoke Groq."""
    stats_snapshot = compute_workshop_stats(workshop.id, db).model_dump(mode="json")
    speakers, sessions, feedback_rows, documents = _load_workshop_ai_inputs(workshop, db)
    context = build_prompt_context(
        workshop=workshop,
        speakers=speakers,
        sessions=sessions,
        stats_snapshot=stats_snapshot,
        feedback_rows=feedback_rows,
        documents=documents,
    )
    messages = build_full_report_messages(context)

    try:
        sections, model_used = groq_client.generate_validated_json(
            messages=messages,
            validator=lambda parsed: validate_full_report_sections(parsed, speakers),
        )
    except (GroqConfigurationError, GroqUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except GroqMalformedResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return sections, stats_snapshot, model_used


def _create_report_version(
    workshop: Workshop,
    db: Session,
    groq_client: GroqClient,
    title: Optional[str] = None,
    signatory_name: Optional[str] = None,
    signatory_title: Optional[str] = None,
) -> Report:
    """Generate and persist a new versioned report for a workshop."""
    sections, stats_snapshot, model_used = _call_groq_for_full_report(
        groq_client=groq_client,
        workshop=workshop,
        db=db,
    )
    max_version = (
        db.query(func.max(Report.version))
        .filter(Report.workshop_id == workshop.id)
        .scalar()
        or 0
    )
    report = Report(
        workshop_id=workshop.id,
        version=max_version + 1,
        title=title or f"{workshop.title} — Post-Event Report",
        status="draft",
        sections=sections,
        stats_snapshot=stats_snapshot,
        ai_model_used=model_used,
        signatory_name=signatory_name,
        signatory_title=signatory_title,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get(
    "/workshops/{workshop_id}/reports",
    response_model=List[ReportResponse],
    summary="List all report versions for an owned workshop",
)
def list_workshop_reports(
    workshop_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ReportResponse]:
    """Return all generated report versions for an owned workshop (newest first)."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    reports = (
        db.query(Report)
        .filter(Report.workshop_id == workshop.id)
        .order_by(Report.version.desc())
        .all()
    )
    return [ReportResponse.model_validate(r) for r in reports]


@router.post(
    "/workshops/{workshop_id}/reports/generate",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(report_generation_rate_limit)],
    summary="Generate a new AI-drafted report version with fresh stats",
)
def generate_report(
    workshop_id: int,
    payload: ReportGenerateRequest = Body(default_factory=ReportGenerateRequest),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> ReportResponse:
    """Compute fresh stats, draft narrative via Groq, and save a new report version."""
    workshop = get_owned_workshop(workshop_id, current_user, db)
    report = _create_report_version(
        workshop=workshop,
        db=db,
        groq_client=groq_client,
        title=payload.title,
        signatory_name=payload.signatory_name or current_user.full_name,
        signatory_title=payload.signatory_title,
    )
    return ReportResponse.model_validate(report)


@router.get(
    "/reports/{report_id}",
    response_model=ReportResponse,
    summary="Get a single report version",
)
def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportResponse:
    """Fetch a single report owned by the authenticated organizer."""
    report = get_owned_report(report_id, current_user, db)
    return ReportResponse.model_validate(report)


@router.put(
    "/reports/{report_id}",
    response_model=ReportResponse,
    summary="Edit report sections, status, title, or signatory details",
)
def update_report(
    report_id: int,
    payload: ReportUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportResponse:
    """Update report status (draft/reviewed/final), edited narrative sections, or signatory."""
    report = get_owned_report(report_id, current_user, db)
    updates = payload.model_dump(exclude_unset=True)

    if "sections" in updates and updates["sections"] is not None:
        section_patch = payload.sections.model_dump(exclude_unset=True)
        merged_sections = dict(report.sections or {})
        for key, value in section_patch.items():
            if value is not None:
                merged_sections[key] = value
        report.sections = merged_sections

    for field in ("title", "status", "signatory_name", "signatory_title"):
        if field in updates and updates[field] is not None:
            setattr(report, field, updates[field])

    db.commit()
    db.refresh(report)
    return ReportResponse.model_validate(report)


@router.delete(
    "/reports/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a report version",
)
def delete_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an owned report version."""
    report = get_owned_report(report_id, current_user, db)
    db.delete(report)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/reports/{report_id}/regenerate",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(report_generation_rate_limit)],
    summary="Regenerate an entire report with fresh stats as a new version (preserving old versions)",
)
def regenerate_report_new_version(
    report_id: int,
    payload: ReportGenerateRequest = Body(default_factory=ReportGenerateRequest),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> ReportResponse:
    """Create a brand-new report version with freshly computed statistics while keeping older versions."""
    existing = get_owned_report(report_id, current_user, db)
    report = _create_report_version(
        workshop=existing.workshop,
        db=db,
        groq_client=groq_client,
        title=payload.title or existing.title,
        signatory_name=payload.signatory_name or existing.signatory_name,
        signatory_title=payload.signatory_title or existing.signatory_title,
    )
    return ReportResponse.model_validate(report)


@router.post(
    "/reports/{report_id}/sections/{section_name}/regenerate",
    response_model=ReportResponse,
    dependencies=[Depends(report_generation_rate_limit)],
    summary="Regenerate a single report section via Groq AI",
)
def regenerate_report_section(
    report_id: int,
    section_name: str,
    payload: ReportSectionRegenerateRequest = Body(
        default_factory=ReportSectionRegenerateRequest
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> ReportResponse:
    """Regenerate only the named narrative section, optionally refreshing stats_snapshot."""
    if section_name not in ALL_REPORT_SECTION_KEYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Invalid section '{section_name}'. Allowed sections: "
                f"{', '.join(ALL_REPORT_SECTION_KEYS)}."
            ),
        )

    report = get_owned_report(report_id, current_user, db)
    workshop = report.workshop

    stats_snapshot = (
        compute_workshop_stats(workshop.id, db).model_dump(mode="json")
        if payload.refresh_stats
        else dict(report.stats_snapshot or {})
    )
    speakers, sessions, feedback_rows, documents = _load_workshop_ai_inputs(workshop, db)
    context = build_prompt_context(
        workshop=workshop,
        speakers=speakers,
        sessions=sessions,
        stats_snapshot=stats_snapshot,
        feedback_rows=feedback_rows,
        documents=documents,
    )
    messages = build_section_regenerate_messages(
        section_name=section_name,
        context=context,
        current_sections=report.sections or {},
        instruction=payload.instruction,
    )

    try:
        validated_dict, model_used = groq_client.generate_validated_json(
            messages=messages,
            validator=lambda parsed: {
                section_name: validate_single_section_response(
                    section_name, parsed, speakers
                )
            },
        )
    except (GroqConfigurationError, GroqUnavailableError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except GroqMalformedResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    new_sections = dict(report.sections or {})
    new_sections[section_name] = validated_dict[section_name]
    report.sections = new_sections
    if payload.refresh_stats:
        report.stats_snapshot = stats_snapshot
    report.ai_model_used = model_used

    db.commit()
    db.refresh(report)
    return ReportResponse.model_validate(report)


@router.get(
    "/reports/{report_id}/export",
    summary="Export an owned report as a streamed DOCX or PDF document",
)
def export_report(
    report_id: int,
    format: str = Query(..., description="Export format: docx or pdf"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Build and stream a formal DOCX or PDF report from stored sections and frozen stats_snapshot."""
    fmt = format.strip().lower()
    if fmt not in ("docx", "pdf"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unsupported export format. Supported formats: docx, pdf.",
        )

    report = get_owned_report(report_id, current_user, db)
    workshop = report.workshop
    speakers, sessions, _, _ = _load_workshop_ai_inputs(workshop, db)

    if fmt == "docx":
        payload_bytes = build_docx_report_bytes(
            report=report,
            workshop=workshop,
            speakers=speakers,
            sessions=sessions,
        )
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        payload_bytes = build_pdf_report_bytes(
            report=report,
            workshop=workshop,
            speakers=speakers,
            sessions=sessions,
        )
        media_type = "application/pdf"

    safe_title = sanitize_filename(workshop.title)
    stem = safe_title.rsplit(".", 1)[0] if "." in safe_title else safe_title
    safe_filename = f"{stem}_v{report.version}.{fmt}"

    return StreamingResponse(
        io.BytesIO(payload_bytes),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}"'},
    )
