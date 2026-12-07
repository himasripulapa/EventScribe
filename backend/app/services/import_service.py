"""CSV and Excel import, validation, template generation, and formula-injection protection."""

import csv
from dataclasses import dataclass
from datetime import datetime
import io
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from zipfile import BadZipFile

from fastapi import HTTPException, UploadFile, status
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import EmailStr, TypeAdapter, ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.core.datetime_utils import effective_workshop_end, ensure_utc
from app.core.text_utils import neutralize_formula_injection
from app.services.extraction_service import sanitize_filename
from app.models.feedback import Feedback
from app.models.participant import Participant
from app.models.session import Session as WorkshopSession
from app.models.speaker import Speaker
from app.models.workshop import Workshop
from app.schemas.import_stats import (
    ImportEntityType,
    ImportPreviewResponse,
    ImportResultResponse,
    ImportRowError,
    TemplateFormat,
)

MAX_IMPORT_FILE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_IMPORT_ROWS = 5000
ALLOWED_IMPORT_EXTENSIONS = {".csv", ".xlsx"}

VALID_ROLES = {"student", "faculty", "researcher", "industry", "other"}
VALID_SESSION_TYPES = {"keynote", "talk", "hands-on", "panel", "break", "other"}
TRUE_VALUES = {"yes", "true", "1"}
FALSE_VALUES = {"no", "false", "0"}

_EMAIL_ADAPTER = TypeAdapter(EmailStr)

TEMPLATE_SPEC: Dict[ImportEntityType, Dict[str, Any]] = {
    "participants": {
        "headers": [
            "full_name",
            "email",
            "department",
            "year_of_study",
            "institution",
            "role",
            "registered",
            "attended",
        ],
        "required": {"full_name"},
        "sample": [
            "Ananya Sharma",
            "ananya.sharma@example.edu",
            "Computer Science",
            "3rd Year",
            "National Institute of Technology",
            "student",
            "yes",
            "yes",
        ],
    },
    "feedback": {
        "headers": [
            "overall_rating",
            "content_rating",
            "speaker_rating",
            "organization_rating",
            "would_recommend",
            "comments",
            "highlights",
            "suggestions",
            "participant_email",
        ],
        "required": {
            "overall_rating",
            "content_rating",
            "speaker_rating",
            "organization_rating",
        },
        "sample": [
            5,
            5,
            4,
            5,
            "yes",
            "Very practical hands-on exercises and clear explanations.",
            "Live Kubernetes debugging lab",
            "More time for Q&A",
            "ananya.sharma@example.edu",
        ],
    },
    "speakers": {
        "headers": [
            "name",
            "title",
            "organization",
            "email",
            "bio",
            "expertise",
            "photo_url",
        ],
        "required": {"name"},
        "sample": [
            "Dr. Maya Lin",
            "Principal Systems Architect",
            "CloudWorks Labs",
            "maya.lin@cloudworks.example",
            "15 years building large-scale distributed cloud infrastructure.",
            "Kubernetes, Distributed Systems, Observability",
            "",
        ],
    },
    "sessions": {
        "headers": [
            "title",
            "session_type",
            "start_time",
            "end_time",
            "location",
            "sort_order",
            "speaker_email",
            "description",
        ],
        "required": {"title", "start_time", "end_time"},
        "sample": [
            "Opening Keynote: Modern Cloud Architecture",
            "keynote",
            "2026-12-15T09:30:00Z",
            "2026-12-15T11:00:00Z",
            "Main Auditorium",
            1,
            "maya.lin@cloudworks.example",
            "Overview of cloud-native patterns and observability.",
        ],
    },
}


@dataclass
class ParsedImportResult:
    """Internal result of parsing and validating an import upload."""

    entity_type: ImportEntityType
    filename: str
    total_rows: int
    valid_rows: List[Dict[str, Any]]
    errors: List[ImportRowError]


def _normalize_header(raw: Any) -> str:
    if raw is None:
        return ""
    return str(raw).strip().lower().replace(" ", "_")


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _cell_to_clean_str(value: Any) -> Optional[str]:
    if _is_blank(value):
        return None
    return str(value).strip()


def _safe_text_cell(value: Any) -> Optional[str]:
    cleaned = _cell_to_clean_str(value)
    if cleaned is None:
        return None
    return neutralize_formula_injection(cleaned)


def _parse_bool_cell(value: Any, default: bool, field_name: str) -> bool:
    if _is_blank(value):
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        if value == 1:
            return True
        if value == 0:
            return False
        raise ValueError(f"{field_name} must be yes/no, true/false, or 1/0.")
    if isinstance(value, float):
        if value == 1.0:
            return True
        if value == 0.0:
            return False
        raise ValueError(f"{field_name} must be yes/no, true/false, or 1/0.")

    text = str(value).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise ValueError(f"{field_name} must be yes/no, true/false, or 1/0.")


def _parse_rating_cell(value: Any, field_name: str) -> int:
    if _is_blank(value):
        raise ValueError(f"{field_name} is required and must be an integer from 1 to 5.")
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer from 1 to 5.")
    if isinstance(value, float):
        raise ValueError(f"{field_name} must be an integer from 1 to 5 (floats not allowed).")
    if isinstance(value, int):
        rating = value
    else:
        text = str(value).strip()
        if not text.isdigit():
            raise ValueError(f"{field_name} must be an integer from 1 to 5.")
        rating = int(text)

    if rating < 1 or rating > 5:
        raise ValueError(f"{field_name} must be between 1 and 5.")
    return rating


def _parse_email_cell(value: Any, field_name: str) -> Optional[str]:
    text = _cell_to_clean_str(value)
    if text is None:
        return None
    try:
        validated = _EMAIL_ADAPTER.validate_python(text)
    except PydanticValidationError as exc:
        raise ValueError(f"Invalid email address in {field_name}: '{text}'.") from exc
    return str(validated).strip().lower()


def _parse_datetime_cell(value: Any, field_name: str) -> datetime:
    if _is_blank(value):
        raise ValueError(f"{field_name} is required.")
    if isinstance(value, datetime):
        return ensure_utc(value)
    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid ISO datetime (e.g. 2026-12-15T10:00:00Z).") from exc
    return ensure_utc(parsed)


async def _read_upload_rows(
    file: UploadFile,
    required_headers: Set[str],
) -> Tuple[str, List[Tuple[int, Dict[str, Any]]]]:
    """Validate file extension, size (<=2MB), encoding (utf-8-sig), and parse rows."""
    raw_name = Path(file.filename or "upload").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_IMPORT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only .csv and .xlsx files are accepted.",
        )
    filename = sanitize_filename(raw_name, expected_ext=ext)

    raw_bytes = await file.read(MAX_IMPORT_FILE_BYTES + 1)
    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded import file is empty.",
        )
    if len(raw_bytes) > MAX_IMPORT_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Uploaded file exceeds the maximum import size of 2 MB.",
        )

    rows: List[Tuple[int, Dict[str, Any]]] = []
    if ext == ".csv":
        if b"\x00" in raw_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file must be plain UTF-8 text without binary null bytes.",
            )
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file must be UTF-8 encoded (utf-8 or utf-8-sig).",
            ) from exc

        reader = csv.reader(io.StringIO(text))
        raw_rows = list(reader)
        if not raw_rows:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file contains no header row.",
            )
        headers = [_normalize_header(h) for h in raw_rows[0]]
        for idx, values in enumerate(raw_rows[1:], start=2):
            if all(_is_blank(v) for v in values):
                continue
            row_dict = {
                headers[col_i]: values[col_i] if col_i < len(values) else None
                for col_i in range(len(headers))
                if headers[col_i]
            }
            rows.append((idx, row_dict))
    else:
        if not raw_bytes.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted .xlsx workbook (missing ZIP signature).",
            )
        try:
            wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=False)
        except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted .xlsx workbook.",
            ) from exc

        try:
            ws = wb.active
            if ws is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="XLSX workbook has no active worksheet.",
                )
            iterator = ws.iter_rows(values_only=True)
            header_row = next(iterator, None)
            if header_row is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="XLSX worksheet contains no header row.",
                )
            headers = [_normalize_header(h) for h in header_row]
            for idx, values in enumerate(iterator, start=2):
                if values is None or all(_is_blank(v) for v in values):
                    continue
                row_dict = {
                    headers[col_i]: values[col_i] if col_i < len(values) else None
                    for col_i in range(len(headers))
                    if headers[col_i]
                }
                rows.append((idx, row_dict))
        finally:
            wb.close()

    present_headers = {h for h in headers if h}
    missing = sorted(required_headers - present_headers)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required column(s): {', '.join(missing)}.",
        )

    if len(rows) > MAX_IMPORT_ROWS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Import file exceeds the maximum limit of {MAX_IMPORT_ROWS} rows.",
        )

    return filename, rows


def _validate_participant_rows(
    workshop: Workshop,
    rows: List[Tuple[int, Dict[str, Any]]],
    db: Session,
) -> Tuple[List[Dict[str, Any]], List[ImportRowError]]:
    existing_emails: Set[str] = {
        email.lower()
        for (email,) in db.query(Participant.email)
        .filter(Participant.workshop_id == workshop.id, Participant.email.isnot(None))
        .all()
        if email
    }
    seen_emails: Set[str] = set()
    valid_rows: List[Dict[str, Any]] = []
    errors: List[ImportRowError] = []

    for row_num, raw in rows:
        row_errors: List[ImportRowError] = []

        full_name = _safe_text_cell(raw.get("full_name"))
        if not full_name or len(full_name.strip("'")) < 2:
            row_errors.append(
                ImportRowError(
                    row=row_num,
                    field="full_name",
                    message="full_name is required and must be at least 2 characters.",
                )
            )

        email: Optional[str] = None
        try:
            email = _parse_email_cell(raw.get("email"), "email")
            if email:
                if email in existing_emails or email in seen_emails:
                    row_errors.append(
                        ImportRowError(
                            row=row_num,
                            field="email",
                            message=f"Duplicate email '{email}' already exists in this workshop or earlier in the file.",
                        )
                    )
        except ValueError as exc:
            row_errors.append(ImportRowError(row=row_num, field="email", message=str(exc)))

        role = (_cell_to_clean_str(raw.get("role")) or "student").lower()
        if role not in VALID_ROLES:
            row_errors.append(
                ImportRowError(
                    row=row_num,
                    field="role",
                    message=f"Invalid role '{role}'. Must be one of: {', '.join(sorted(VALID_ROLES))}.",
                )
            )

        registered = True
        try:
            registered = _parse_bool_cell(raw.get("registered"), True, "registered")
        except ValueError as exc:
            row_errors.append(ImportRowError(row=row_num, field="registered", message=str(exc)))

        attended = False
        try:
            attended = _parse_bool_cell(raw.get("attended"), False, "attended")
        except ValueError as exc:
            row_errors.append(ImportRowError(row=row_num, field="attended", message=str(exc)))

        if row_errors:
            errors.extend(row_errors)
            continue

        if email:
            seen_emails.add(email)

        valid_rows.append(
            {
                "full_name": full_name,
                "email": email,
                "department": _safe_text_cell(raw.get("department")),
                "year_of_study": _safe_text_cell(raw.get("year_of_study")),
                "institution": _safe_text_cell(raw.get("institution")),
                "role": role,
                "registered": registered,
                "attended": attended,
            }
        )

    return valid_rows, errors


def _validate_feedback_rows(
    workshop: Workshop,
    rows: List[Tuple[int, Dict[str, Any]]],
    db: Session,
) -> Tuple[List[Dict[str, Any]], List[ImportRowError]]:
    email_to_participant_id: Dict[str, int] = {
        email.lower(): pid
        for pid, email in db.query(Participant.id, Participant.email)
        .filter(Participant.workshop_id == workshop.id, Participant.email.isnot(None))
        .all()
        if email
    }
    valid_rows: List[Dict[str, Any]] = []
    errors: List[ImportRowError] = []

    rating_fields = (
        "overall_rating",
        "content_rating",
        "speaker_rating",
        "organization_rating",
    )

    for row_num, raw in rows:
        row_errors: List[ImportRowError] = []
        ratings: Dict[str, int] = {}

        for field in rating_fields:
            try:
                ratings[field] = _parse_rating_cell(raw.get(field), field)
            except ValueError as exc:
                row_errors.append(ImportRowError(row=row_num, field=field, message=str(exc)))

        would_recommend = True
        try:
            would_recommend = _parse_bool_cell(
                raw.get("would_recommend"), True, "would_recommend"
            )
        except ValueError as exc:
            row_errors.append(
                ImportRowError(row=row_num, field="would_recommend", message=str(exc))
            )

        participant_id: Optional[int] = None
        try:
            participant_email = _parse_email_cell(
                raw.get("participant_email"), "participant_email"
            )
            if participant_email:
                participant_id = email_to_participant_id.get(participant_email)
        except ValueError as exc:
            row_errors.append(
                ImportRowError(row=row_num, field="participant_email", message=str(exc))
            )

        if row_errors:
            errors.extend(row_errors)
            continue

        valid_rows.append(
            {
                "participant_id": participant_id,
                **ratings,
                "would_recommend": would_recommend,
                "comments": _safe_text_cell(raw.get("comments")),
                "highlights": _safe_text_cell(raw.get("highlights")),
                "suggestions": _safe_text_cell(raw.get("suggestions")),
            }
        )

    return valid_rows, errors


def _validate_speaker_rows(
    _workshop: Workshop,
    rows: List[Tuple[int, Dict[str, Any]]],
    _db: Session,
) -> Tuple[List[Dict[str, Any]], List[ImportRowError]]:
    valid_rows: List[Dict[str, Any]] = []
    errors: List[ImportRowError] = []

    for row_num, raw in rows:
        row_errors: List[ImportRowError] = []
        name = _safe_text_cell(raw.get("name"))
        if not name or len(name.strip("'")) < 2:
            row_errors.append(
                ImportRowError(
                    row=row_num,
                    field="name",
                    message="name is required and must be at least 2 characters.",
                )
            )

        email: Optional[str] = None
        try:
            email = _parse_email_cell(raw.get("email"), "email")
        except ValueError as exc:
            row_errors.append(ImportRowError(row=row_num, field="email", message=str(exc)))

        if row_errors:
            errors.extend(row_errors)
            continue

        valid_rows.append(
            {
                "name": name,
                "title": _safe_text_cell(raw.get("title")),
                "organization": _safe_text_cell(raw.get("organization")),
                "email": email,
                "bio": _safe_text_cell(raw.get("bio")),
                "expertise": _safe_text_cell(raw.get("expertise")),
                "photo_url": _safe_text_cell(raw.get("photo_url")),
            }
        )

    return valid_rows, errors


def _validate_session_rows(
    workshop: Workshop,
    rows: List[Tuple[int, Dict[str, Any]]],
    db: Session,
) -> Tuple[List[Dict[str, Any]], List[ImportRowError]]:
    speakers = db.query(Speaker).filter(Speaker.workshop_id == workshop.id).all()
    speaker_ids = {sp.id for sp in speakers}
    speaker_email_map = {
        sp.email.lower(): sp.id for sp in speakers if sp.email
    }

    w_start = ensure_utc(workshop.start_date)
    w_end = effective_workshop_end(workshop.end_date)

    valid_rows: List[Dict[str, Any]] = []
    errors: List[ImportRowError] = []

    for row_num, raw in rows:
        row_errors: List[ImportRowError] = []

        title = _safe_text_cell(raw.get("title"))
        if not title or len(title.strip("'")) < 2:
            row_errors.append(
                ImportRowError(
                    row=row_num,
                    field="title",
                    message="title is required and must be at least 2 characters.",
                )
            )

        session_type = (_cell_to_clean_str(raw.get("session_type")) or "talk").lower()
        if session_type not in VALID_SESSION_TYPES:
            row_errors.append(
                ImportRowError(
                    row=row_num,
                    field="session_type",
                    message=(
                        f"Invalid session_type '{session_type}'. Must be one of: "
                        f"{', '.join(sorted(VALID_SESSION_TYPES))}."
                    ),
                )
            )

        start_time: Optional[datetime] = None
        end_time: Optional[datetime] = None
        try:
            start_time = _parse_datetime_cell(raw.get("start_time"), "start_time")
        except ValueError as exc:
            row_errors.append(ImportRowError(row=row_num, field="start_time", message=str(exc)))
        try:
            end_time = _parse_datetime_cell(raw.get("end_time"), "end_time")
        except ValueError as exc:
            row_errors.append(ImportRowError(row=row_num, field="end_time", message=str(exc)))

        if start_time and end_time:
            if end_time <= start_time:
                row_errors.append(
                    ImportRowError(
                        row=row_num,
                        field="end_time",
                        message="Session end_time must be after start_time.",
                    )
                )
            elif start_time < w_start or end_time > w_end:
                row_errors.append(
                    ImportRowError(
                        row=row_num,
                        field="start_time",
                        message="Session times must fall within the workshop date range.",
                    )
                )

        sort_order = 0
        raw_sort = raw.get("sort_order")
        if not _is_blank(raw_sort):
            if isinstance(raw_sort, bool) or isinstance(raw_sort, float):
                row_errors.append(
                    ImportRowError(
                        row=row_num,
                        field="sort_order",
                        message="sort_order must be a non-negative integer.",
                    )
                )
            elif isinstance(raw_sort, int):
                sort_order = raw_sort
            elif str(raw_sort).strip().isdigit():
                sort_order = int(str(raw_sort).strip())
            else:
                row_errors.append(
                    ImportRowError(
                        row=row_num,
                        field="sort_order",
                        message="sort_order must be a non-negative integer.",
                    )
                )
            if sort_order < 0:
                row_errors.append(
                    ImportRowError(
                        row=row_num,
                        field="sort_order",
                        message="sort_order must be a non-negative integer.",
                    )
                )

        speaker_id: Optional[int] = None
        raw_speaker_id = raw.get("speaker_id")
        if not _is_blank(raw_speaker_id):
            try:
                candidate_id = int(str(raw_speaker_id).strip())
                if candidate_id not in speaker_ids:
                    row_errors.append(
                        ImportRowError(
                            row=row_num,
                            field="speaker_id",
                            message=f"Speaker ID {candidate_id} does not exist in this workshop.",
                        )
                    )
                else:
                    speaker_id = candidate_id
            except ValueError:
                row_errors.append(
                    ImportRowError(
                        row=row_num,
                        field="speaker_id",
                        message="speaker_id must be a valid integer.",
                    )
                )
        elif not _is_blank(raw.get("speaker_email")):
            try:
                sp_email = _parse_email_cell(raw.get("speaker_email"), "speaker_email")
                if sp_email and sp_email not in speaker_email_map:
                    row_errors.append(
                        ImportRowError(
                            row=row_num,
                            field="speaker_email",
                            message=f"No speaker with email '{sp_email}' exists in this workshop.",
                        )
                    )
                elif sp_email:
                    speaker_id = speaker_email_map[sp_email]
            except ValueError as exc:
                row_errors.append(
                    ImportRowError(row=row_num, field="speaker_email", message=str(exc))
                )

        if row_errors:
            errors.extend(row_errors)
            continue

        valid_rows.append(
            {
                "speaker_id": speaker_id,
                "title": title,
                "description": _safe_text_cell(raw.get("description")),
                "session_type": session_type,
                "start_time": start_time,
                "end_time": end_time,
                "location": _safe_text_cell(raw.get("location")),
                "sort_order": sort_order,
            }
        )

    return valid_rows, errors


def _insert_participants(workshop: Workshop, valid_rows: List[Dict[str, Any]], db: Session) -> None:
    db.add_all([Participant(workshop_id=workshop.id, **row) for row in valid_rows])


def _insert_feedback(workshop: Workshop, valid_rows: List[Dict[str, Any]], db: Session) -> None:
    db.add_all([Feedback(workshop_id=workshop.id, source="import", **row) for row in valid_rows])


def _insert_speakers(workshop: Workshop, valid_rows: List[Dict[str, Any]], db: Session) -> None:
    db.add_all([Speaker(workshop_id=workshop.id, **row) for row in valid_rows])


def _insert_sessions(workshop: Workshop, valid_rows: List[Dict[str, Any]], db: Session) -> None:
    db.add_all([WorkshopSession(workshop_id=workshop.id, **row) for row in valid_rows])


ValidatorFn = Callable[
    [Workshop, List[Tuple[int, Dict[str, Any]]], Session],
    Tuple[List[Dict[str, Any]], List[ImportRowError]],
]
InserterFn = Callable[[Workshop, List[Dict[str, Any]], Session], None]

ENTITY_DISPATCH: Dict[ImportEntityType, Tuple[ValidatorFn, InserterFn]] = {
    "participants": (_validate_participant_rows, _insert_participants),
    "feedback": (_validate_feedback_rows, _insert_feedback),
    "speakers": (_validate_speaker_rows, _insert_speakers),
    "sessions": (_validate_session_rows, _insert_sessions),
}


async def parse_and_validate_import(
    entity_type: ImportEntityType,
    workshop: Workshop,
    file: UploadFile,
    db: Session,
) -> ParsedImportResult:
    """Parse an uploaded CSV/XLSX file and validate all rows without writing to DB."""
    spec = TEMPLATE_SPEC[entity_type]
    filename, rows = await _read_upload_rows(file, spec["required"])
    validator, _ = ENTITY_DISPATCH[entity_type]
    valid_rows, errors = validator(workshop, rows, db)

    return ParsedImportResult(
        entity_type=entity_type,
        filename=filename,
        total_rows=len(rows),
        valid_rows=valid_rows,
        errors=errors,
    )


async def preview_import(
    entity_type: ImportEntityType,
    workshop: Workshop,
    file: UploadFile,
    db: Session,
) -> ImportPreviewResponse:
    """Preview and validate an import upload without modifying the database."""
    parsed = await parse_and_validate_import(entity_type, workshop, file, db)
    serializable_rows = [
        {
            k: (v.isoformat() if isinstance(v, datetime) else v)
            for k, v in row.items()
        }
        for row in parsed.valid_rows
    ]
    return ImportPreviewResponse(
        entity_type=parsed.entity_type,
        filename=parsed.filename,
        total_rows=parsed.total_rows,
        valid_count=len(parsed.valid_rows),
        error_count=len(parsed.errors),
        valid_rows=serializable_rows,
        errors=parsed.errors,
    )


async def commit_import(
    entity_type: ImportEntityType,
    workshop: Workshop,
    file: UploadFile,
    db: Session,
    import_valid_only: bool = False,
) -> ImportResultResponse:
    """Validate and persist imported rows; optionally skip invalid rows when import_valid_only=True."""
    parsed = await parse_and_validate_import(entity_type, workshop, file, db)

    if parsed.errors and not import_valid_only:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": (
                    f"Import aborted with {len(parsed.errors)} validation error(s). "
                    "Fix errors or pass import_valid_only=true to import valid rows only."
                ),
                "errors": [err.model_dump() for err in parsed.errors],
            },
        )

    if parsed.valid_rows:
        _, inserter = ENTITY_DISPATCH[entity_type]
        inserter(workshop, parsed.valid_rows, db)
        db.commit()

    imported_count = len(parsed.valid_rows)
    skipped_count = parsed.total_rows - imported_count
    return ImportResultResponse(
        entity_type=parsed.entity_type,
        filename=parsed.filename,
        total_rows=parsed.total_rows,
        imported_count=imported_count,
        skipped_count=skipped_count,
        errors=parsed.errors,
    )


def build_template_bytes(
    entity_type: ImportEntityType,
    fmt: TemplateFormat = "csv",
) -> Tuple[bytes, str, str]:
    """Generate downloadable CSV or XLSX import template bytes, media_type, and filename."""
    spec = TEMPLATE_SPEC[entity_type]
    headers: List[str] = spec["headers"]
    sample: List[Any] = spec["sample"]

    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(headers)
        writer.writerow(sample)
        content = buffer.getvalue().encode("utf-8-sig")
        return content, "text/csv; charset=utf-8", f"{entity_type}_template.csv"

    wb = Workbook()
    ws = wb.active
    ws.title = entity_type
    ws.append(headers)
    ws.append(sample)
    out = io.BytesIO()
    wb.save(out)
    wb.close()
    return (
        out.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        f"{entity_type}_template.xlsx",
    )
