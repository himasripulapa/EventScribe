"""Stage 6A tests: Flat 2D Agg charts and DOCX report export."""

import io
import json

import docx
import httpx

from app.ai.groq_client import GroqClient, get_groq_client
from app.core.config import get_settings
from app.services.chart_service import generate_report_charts


def _register_and_headers(client, email: str, full_name: str = "Organizer"):
    resp = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _mock_groq_for_client(client, sections_payload: dict):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(sections_payload)}}]},
        )

    client.app.dependency_overrides[get_groq_client] = lambda: GroqClient(
        sleep_fn=lambda _s: None,
        transport=httpx.MockTransport(handler),
    )


def _extract_all_docx_text(document: docx.Document) -> str:
    parts = [p.text for p in document.paragraphs if p.text]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    parts.append(cell.text)
    for section in document.sections:
        for p in section.footer.paragraphs:
            if p.text:
                parts.append(p.text)
    return "\n".join(parts)


def test_chart_service_empty_and_populated():
    """Empty stats produce no charts; populated stats produce valid PNGs."""
    empty_charts = generate_report_charts(
        {"breakdown_by_department": [], "feedback_count": 0}
    )
    assert empty_charts["department_attendance"] is None
    assert empty_charts["category_averages"] is None
    assert empty_charts["rating_distribution"] is None

    populated_charts = generate_report_charts(
        {
            "breakdown_by_department": [
                {"label": "CSE", "registered": 10, "attended": 8, "attendance_rate": 80.0},
                {"label": "ECE", "registered": 5, "attended": 4, "attendance_rate": 80.0},
            ],
            "feedback_count": 3,
            "average_ratings": {
                "overall": 4.5,
                "content": 4.2,
                "speaker": 4.8,
                "organization": 4.0,
                "combined_average": 4.38,
            },
            "rating_distribution": {
                "overall": {"1": 0, "2": 0, "3": 0, "4": 1, "5": 2},
                "content": {"1": 0, "2": 0, "3": 1, "4": 1, "5": 1},
                "speaker": {"1": 0, "2": 0, "3": 0, "4": 1, "5": 2},
                "organization": {"1": 0, "2": 0, "3": 1, "4": 1, "5": 1},
            },
        }
    )
    for key in ("department_attendance", "category_averages", "rating_distribution"):
        png = populated_charts[key]
        assert png is not None
        assert png.startswith(b"\x89PNG\r\n\x1a\n")


def test_docx_export_full_headings_charts_unicode_and_frozen_stats(client, monkeypatch):
    """DOCX export includes all headings in order, valid PNG charts, Unicode/XML chars, and frozen stats."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_mock_key_value")
    get_settings.cache_clear()

    owner_headers = _register_and_headers(client, "docx_owner@uni.edu", "Dr. Elena Vance")
    other_headers = _register_and_headers(client, "docx_other@uni.edu", "Other User")

    # Workshop title includes unsafe filename chars + &, <, > + non-ASCII
    w = client.post(
        "/workshops",
        json={
            "title": '../../AI & ML <Bootcamp> — Café Résumé 日本語',
            "subtitle": "Hands-on Systems & Safety",
            "organizer_department": "CSE",
            "institution_name": "NIT",
            "venue": "Hall <A> & Lab 1",
            "start_date": "2026-12-15",
            "end_date": "2026-12-15",
        },
        headers=owner_headers,
    ).json()
    wid = w["id"]

    sp = client.post(
        f"/workshops/{wid}/speakers",
        json={
            "name": "Prof. José García",
            "title": "Research Lead",
            "organization": "AI & Co.",
            "bio": "Specializes in multilingual NLP & <safety>.",
            "expertise": "NLP, Safety",
        },
        headers=owner_headers,
    ).json()

    client.post(
        f"/workshops/{wid}/sessions",
        json={
            "speaker_id": sp["id"],
            "title": "Keynote: Trustworthy AI & Eval",
            "session_type": "keynote",
            "start_time": "2026-12-15T09:30:00Z",
            "end_time": "2026-12-15T11:00:00Z",
            "location": "Hall <A>",
        },
        headers=owner_headers,
    )

    client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "P1", "department": "CSE", "registered": True, "attended": True},
        headers=owner_headers,
    )
    client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "P2", "department": "ECE", "registered": True, "attended": False},
        headers=owner_headers,
    )
    client.post(
        f"/workshops/{wid}/feedback",
        json={
            "overall_rating": 5,
            "content_rating": 4,
            "speaker_rating": 5,
            "organization_rating": 4,
            "would_recommend": True,
            "comments": "Great café & <hands-on> session!",
        },
        headers=owner_headers,
    )

    _mock_groq_for_client(
        client,
        {
            "executive_summary": "Summary with & <special> characters and 日本語.",
            "background_and_objectives": "Background narrative.",
            "key_outcomes": "Key outcomes narrative.",
            "feedback_themes": "Positive themes.",
            "recommendations": "Keep hands-on format.",
            "conclusion": "Formal conclusion.",
            "speaker_bios": [
                {
                    "speaker_id": sp["id"],
                    "name": sp["name"],
                    "polished_bio": "Prof. José García leads multilingual NLP & <safety> research.",
                }
            ],
        },
    )

    rep = client.post(
        f"/workshops/{wid}/reports/generate",
        json={"signatory_name": "Dr. Dean", "signatory_title": "Dean of Engineering"},
        headers=owner_headers,
    ).json()
    rid = rep["id"]

    # Add an extra participant AFTER generation to prove export uses frozen stats_snapshot (2, not 3)
    client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "Late Entry", "department": "MECH", "registered": True, "attended": True},
        headers=owner_headers,
    )

    # Ownership check -> 404
    assert (
        client.get(f"/reports/{rid}/export?format=docx", headers=other_headers).status_code
        == 404
    )

    # Wrong formats -> 422
    assert (
        client.get(f"/reports/{rid}/export?format=txt", headers=owner_headers).status_code
        == 422
    )
    assert (
        client.get(f"/reports/{rid}/export?format=html", headers=owner_headers).status_code
        == 422
    )

    # Export DOCX
    resp = client.get(f"/reports/{rid}/export?format=docx", headers=owner_headers)
    assert resp.status_code == 200
    assert (
        resp.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    cd = resp.headers["content-disposition"]
    assert "attachment; filename=" in cd
    assert ".." not in cd
    assert "<" not in cd
    assert ">" not in cd
    assert cd.endswith('.docx"')

    # Open with python-docx
    document = docx.Document(io.BytesIO(resp.content))
    full_text = _extract_all_docx_text(document)

    # Verify EventScribe branding & footer
    assert "EventScribe" in full_text
    assert "Generated by EventScribe" in full_text

    # Verify never prints literal "None"
    assert "None" not in full_text

    # Verify &, <, > and non-ASCII characters survived
    assert "&" in full_text
    assert "<Bootcamp>" in full_text
    assert "Café Résumé 日本語" in full_text
    assert "Prof. José García" in full_text

    # Verify frozen stats (Total Participants = 2, not 3)
    assert "MECH" not in full_text

    # Verify every heading appears in exact order
    expected_headings = [
        "Executive Summary",
        "Background and Objectives",
        "Event Details",
        "Speaker Profiles",
        "Schedule",
        "Participation Statistics",
        "Feedback Analysis",
        "Key Outcomes",
        "Recommendations",
        "Conclusion",
        "Approval Signature Block",
    ]
    actual_headings = [p.text for p in document.paragraphs if p.style.name.startswith("Heading")]
    assert actual_headings == expected_headings

    # Verify embedded charts are valid PNGs
    png_parts = [
        part.blob
        for part in document.part.related_parts.values()
        if getattr(part, "content_type", "") == "image/png"
    ]
    assert len(png_parts) == 3
    for blob in png_parts:
        assert blob.startswith(b"\x89PNG\r\n\x1a\n")


def test_docx_export_empty_workshop_has_no_data_notes_and_no_errors(client, monkeypatch):
    """Empty workshop (0 speakers, sessions, participants, feedback) exports cleanly."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_mock_key_value")
    get_settings.cache_clear()

    headers = _register_and_headers(client, "docx_empty@uni.edu", "Empty Org")
    w = client.post(
        "/workshops",
        json={
            "title": "Minimal Workshop",
            "start_date": "2026-12-15",
            "end_date": "2026-12-15",
        },
        headers=headers,
    ).json()

    _mock_groq_for_client(
        client,
        {
            "executive_summary": "Minimal summary.",
            "background_and_objectives": "Minimal background.",
            "key_outcomes": "The workshop aimed to introduce core ideas.",
            "feedback_themes": "No feedback themes yet.",
            "recommendations": "Collect feedback on next run.",
            "conclusion": "Concluding remarks.",
            "speaker_bios": [],
        },
    )
    rep = client.post(f"/workshops/{w['id']}/reports/generate", headers=headers).json()

    resp = client.get(f"/reports/{rep['id']}/export?format=docx", headers=headers)
    assert resp.status_code == 200
    document = docx.Document(io.BytesIO(resp.content))
    full_text = _extract_all_docx_text(document)
    assert "No data available." in full_text
    assert "None" not in full_text

    png_parts = [
        part.blob
        for part in document.part.related_parts.values()
        if getattr(part, "content_type", "") == "image/png"
    ]
    assert len(png_parts) == 0
