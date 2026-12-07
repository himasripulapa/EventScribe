"""Pure-Python workshop statistics computation service (zero LLM math)."""

from collections import defaultdict
from typing import Dict, List

from sqlalchemy.orm import Session

from app.models.feedback import Feedback
from app.models.participant import Participant
from app.schemas.import_stats import (
    BreakdownItem,
    CategoryRatingAverages,
    RatingDistribution,
    WorkshopStatsResponse,
)


def _compute_breakdown(participants: List[Participant], attr: str) -> List[BreakdownItem]:
    """Group participants by a categorical attribute and compute attendance metrics."""
    groups: Dict[str, Dict[str, int]] = defaultdict(lambda: {"registered": 0, "attended": 0})
    for p in participants:
        raw_val = getattr(p, attr)
        label = raw_val.strip() if isinstance(raw_val, str) and raw_val.strip() else "Unspecified"
        if p.registered:
            groups[label]["registered"] += 1
        if p.attended:
            groups[label]["attended"] += 1

    items: List[BreakdownItem] = []
    for label, counts in groups.items():
        reg = counts["registered"]
        att = counts["attended"]
        rate = round((att / reg) * 100, 2) if reg > 0 else 0.0
        items.append(
            BreakdownItem(
                label=label,
                registered=reg,
                attended=att,
                attendance_rate=rate,
            )
        )

    items.sort(key=lambda item: (-item.registered, -item.attended, item.label.lower()))
    return items


def _empty_rating_buckets() -> Dict[str, int]:
    return {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}


def compute_workshop_stats(workshop_id: int, db: Session) -> WorkshopStatsResponse:
    """Compute all participation and feedback statistics for a workshop safely."""
    participants = (
        db.query(Participant).filter(Participant.workshop_id == workshop_id).all()
    )
    feedback_entries = (
        db.query(Feedback).filter(Feedback.workshop_id == workshop_id).all()
    )

    total_participants = len(participants)
    registered_count = sum(1 for p in participants if p.registered)
    attended_count = sum(1 for p in participants if p.attended)
    attendance_rate = (
        round((attended_count / registered_count) * 100, 2)
        if registered_count > 0
        else 0.0
    )

    feedback_count = len(feedback_entries)
    feedback_comment_count = sum(
        1 for f in feedback_entries if f.comments and f.comments.strip()
    )
    would_recommend_count = sum(1 for f in feedback_entries if f.would_recommend)
    recommendation_rate = (
        round((would_recommend_count / feedback_count) * 100, 2)
        if feedback_count > 0
        else 0.0
    )

    distributions: Dict[str, Dict[str, int]] = {
        "overall": _empty_rating_buckets(),
        "content": _empty_rating_buckets(),
        "speaker": _empty_rating_buckets(),
        "organization": _empty_rating_buckets(),
    }

    if feedback_count > 0:
        sums = {"overall": 0, "content": 0, "speaker": 0, "organization": 0}
        for entry in feedback_entries:
            rating_map = {
                "overall": entry.overall_rating,
                "content": entry.content_rating,
                "speaker": entry.speaker_rating,
                "organization": entry.organization_rating,
            }
            for cat, val in rating_map.items():
                sums[cat] += val
                if 1 <= val <= 5:
                    distributions[cat][str(val)] += 1

        avg_overall = round(sums["overall"] / feedback_count, 2)
        avg_content = round(sums["content"] / feedback_count, 2)
        avg_speaker = round(sums["speaker"] / feedback_count, 2)
        avg_organization = round(sums["organization"] / feedback_count, 2)
        combined_avg = round(
            (avg_overall + avg_content + avg_speaker + avg_organization) / 4.0, 2
        )
    else:
        avg_overall = 0.0
        avg_content = 0.0
        avg_speaker = 0.0
        avg_organization = 0.0
        combined_avg = 0.0

    return WorkshopStatsResponse(
        workshop_id=workshop_id,
        total_participants=total_participants,
        registered_count=registered_count,
        attended_count=attended_count,
        attendance_rate=attendance_rate,
        breakdown_by_department=_compute_breakdown(participants, "department"),
        breakdown_by_year=_compute_breakdown(participants, "year_of_study"),
        breakdown_by_institution=_compute_breakdown(participants, "institution"),
        breakdown_by_role=_compute_breakdown(participants, "role"),
        feedback_count=feedback_count,
        feedback_comment_count=feedback_comment_count,
        would_recommend_count=would_recommend_count,
        recommendation_rate=recommendation_rate,
        average_ratings=CategoryRatingAverages(
            overall=avg_overall,
            content=avg_content,
            speaker=avg_speaker,
            organization=avg_organization,
            combined_average=combined_avg,
        ),
        rating_distribution=RatingDistribution(**distributions),
    )
