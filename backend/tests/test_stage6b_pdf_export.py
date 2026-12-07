"""Stage 6B tests: ReportLab PDF export with bundled DejaVu Sans Unicode font."""

import io
import json

import httpx
from pypdf import PdfReader

from app.ai.groq_client import GroqClient, get_groq_client
from app.core.config import get_settings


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


def test_pdf_export_headings_unicode_xml_escape_long_wrapping_and_ownership(client, monkeypatch):
    """PDF starts with %PDF, opens in pypdf, handles &, <, >, DejaVu Unicode, long tables/text, and 404/422."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_mock_key_value")
    get_settings.cache_clear()

    owner_headers = _register_and_headers(client, "pdf_owner@uni.edu", "Dr. Organizer")
    other_headers = _register_and_headers(client, "pdf_other@uni.edu", "Other User")

    workshop_title = '../../Café & <Resilient> Systems — Δέλτα v1.0'
    w = client.post(
        "/workshops",
        json={
            "title": workshop_title,
            "subtitle": "Multilingual & <Safe> Engineering",
            "organizer_department": "CSE",
            "institution_name": "NIT",
            "venue": "Hall <A> & Lab 2",
            "start_date": "2026-12-15",
            "end_date": "2026-12-16",
        },
        headers=owner_headers,
    ).json()
    wid = w["id"]

    sp = client.post(
        f"/workshops/{wid}/speakers",
        json={
            "name": "Prof. José García",
            "title": "Lead Architect",
            "organization": "EuroLab & Partners",
            "bio": "Researcher in <safety> and Кириллица text systems.",
            "expertise": "Distributed Systems & Reliability",
        },
        headers=owner_headers,
    ).json()

    # Add 20 sessions to verify long table pagination across pages
    for idx in range(20):
        hour = 9 + (idx % 8)
        day = 15 if idx < 10 else 16
        assert (
            client.post(
                f"/workshops/{wid}/sessions",
                json={
                    "speaker_id": sp["id"],
                    "title": f"Session #{idx + 1}: Architecture & <Tracing> Module",
                    "session_type": "talk",
                    "start_time": f"2026-12-{day}T{hour:02d}:00:00Z",
                    "end_time": f"2026-12-{day}T{hour:02d}:45:00Z",
                    "location": f"Room {idx + 1}",
                    "sort_order": idx + 1,
                },
                headers=owner_headers,
            ).status_code
            == 201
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
            "comments": "Excellent & insightful session!",
        },
        headers=owner_headers,
    )

    long_narrative = "\n\n".join(
        [
            f"Paragraph {i + 1}: Detailed technical evaluation of Café & <Tracing> metrics and system resilience across distributed nodes."
            for i in range(18)
        ]
    )
    _mock_groq_for_client(
        client,
        {
            "executive_summary": "Summary with & <tags>, Café Résumé, Δέλτα, and Кириллица.\n\n" + long_narrative,
            "background_and_objectives": "Background & <objectives> narrative.",
            "key_outcomes": "Key outcomes achieved.",
            "feedback_themes": "Positive participant themes.",
            "recommendations": "Continue hands-on sessions.",
            "conclusion": "Final institutional conclusion.",
            "speaker_bios": [
                {
                    "speaker_id": sp["id"],
                    "name": sp["name"],
                    "polished_bio": "Prof. José García specializes in <safety> & resilient architectures.",
                }
            ],
        },
    )

    rep = client.post(
        f"/workshops/{wid}/reports/generate",
        json={"signatory_name": "Dr. A. Kumar", "signatory_title": "Dean"},
        headers=owner_headers,
    ).json()
    rid = rep["id"]

    # Add another participant AFTER generation; frozen stats_snapshot must remain unchanged
    client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "Late", "department": "CIVIL", "registered": True, "attended": True},
        headers=owner_headers,
    )

    # Ownership check -> 404
    assert (
        client.get(f"/reports/{rid}/export?format=pdf", headers=other_headers).status_code
        == 404
    )

    # Wrong format -> 422
    assert (
        client.get(f"/reports/{rid}/export?format=txt", headers=owner_headers).status_code
        == 422
    )

    # Export PDF
    resp = client.get(f"/reports/{rid}/export?format=pdf", headers=owner_headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    cd = resp.headers["content-disposition"]
    assert "attachment; filename=" in cd
    assert ".." not in cd
    assert "<" not in cd
    assert ">" not in cd
    assert cd.endswith('.pdf"')

    assert resp.content.startswith(b"%PDF")

    reader = PdfReader(io.BytesIO(resp.content))
    assert len(reader.pages) >= 3
    extracted_pages = [page.extract_text() or "" for page in reader.pages]
    full_text = "\n".join(extracted_pages)
    normalized_text = " ".join(full_text.split())

    assert "EventScribe" in full_text
    assert "Generated by EventScribe" in full_text
    assert f"Page 1 of {len(reader.pages)}" in full_text
    assert workshop_title in normalized_text
    assert "Prof. José García" in full_text
    assert "Summary with & <tags>, Café Résumé" in full_text
    assert "Δέλτα" in full_text
    assert "Кириллица" in full_text
    assert "CIVIL" not in full_text  # Frozen stats snapshot preserved
    assert "None" not in full_text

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
    last_pos = -1
    for heading in expected_headings:
        pos = full_text.find(heading)
        assert pos > last_pos, f"Heading '{heading}' missing or out of order in PDF text"
        last_pos = pos


def test_pdf_export_empty_workshop(client, monkeypatch):
    """Empty workshop PDF export completes cleanly with 'No data available.' and no 'None'."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_mock_key_value")
    get_settings.cache_clear()

    headers = _register_and_headers(client, "pdf_empty@uni.edu", "Empty Org")
    w = client.post(
        "/workshops",
        json={
            "title": "Empty PDF Workshop",
            "start_date": "2026-12-15",
            "end_date": "2026-12-15",
        },
        headers=headers,
    ).json()

    _mock_groq_for_client(
        client,
        {
            "executive_summary": "Short summary.",
            "background_and_objectives": "The workshop aimed to introduce concepts.",
            "key_outcomes": "The workshop aimed to provide foundational exposure.",
            "feedback_themes": "No feedback themes yet.",
            "recommendations": "Enable feedback collection.",
            "conclusion": "Concluded.",
            "speaker_bios": [],
        },
    )
    rep = client.post(f"/workshops/{w['id']}/reports/generate", headers=headers).json()

    resp = client.get(f"/reports/{rep['id']}/export?format=pdf", headers=headers)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF")

    reader = PdfReader(io.BytesIO(resp.content))
    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Empty PDF Workshop" in full_text
    assert "No data available." in full_text
    assert "None" not in full_text
