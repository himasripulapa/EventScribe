"""Stage 4 tests: Public feedback links, duplicate/rate/honeypot protection, QR code, and token rotation."""

import io

from PIL import Image

from app.core.config import get_settings
from app.core.rate_limit import reset_rate_limits
from app.models.feedback import Feedback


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


def _create_workshop(client, headers, **overrides):
    payload = {
        "title": "Public Feedback Summit",
        "subtitle": "Annual Engineering Forum",
        "description": "Private organizer description that must not leak publicly.",
        "organizer_department": "Computer Science",
        "institution_name": "Tech University",
        "venue": "Auditorium B",
        "start_date": "2026-12-15",
        "end_date": "2026-12-16",
        "feedback_enabled": True,
    }
    payload.update(overrides)
    resp = client.post("/workshops", json=payload, headers=headers)
    assert resp.status_code == 201
    return resp.json()


def test_public_feedback_get_and_unknown_or_disabled_returns_generic_404(client):
    """GET /public/feedback/{token} exposes only non-sensitive info and returns generic 404 when disabled/unknown."""
    headers = _register_and_headers(client, "pub_get@uni.edu")
    w = _create_workshop(client, headers)
    token = w["feedback_token"]

    # Valid active token
    resp = client.get(f"/public/feedback/{token}")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {
        "title",
        "subtitle",
        "venue",
        "start_date",
        "end_date",
        "organizer_department",
        "institution_name",
    }
    assert body["title"] == "Public Feedback Summit"
    assert "owner_id" not in body
    assert "feedback_token" not in body
    assert "description" not in body

    # Unknown token -> generic 404
    unknown_resp = client.get("/public/feedback/definitely-not-a-valid-token")
    assert unknown_resp.status_code == 404

    # Disable feedback -> identical generic 404 on GET and POST
    assert (
        client.put(
            f"/workshops/{w['id']}",
            json={"feedback_enabled": False},
            headers=headers,
        ).status_code
        == 200
    )
    disabled_get = client.get(f"/public/feedback/{token}")
    assert disabled_get.status_code == 404
    assert disabled_get.json() == unknown_resp.json()

    disabled_post = client.post(
        f"/public/feedback/{token}",
        json={
            "overall_rating": 5,
            "content_rating": 5,
            "speaker_rating": 5,
            "organization_rating": 5,
        },
    )
    assert disabled_post.status_code == 404
    assert disabled_post.json() == unknown_resp.json()


def test_public_feedback_submission_validation_control_chars_and_honeypot(client, db_session):
    """Public POST validates ratings/lengths/extra fields, strips control chars, and honors honeypot."""
    headers = _register_and_headers(client, "pub_post@uni.edu")
    w = _create_workshop(client, headers)
    token = w["feedback_token"]

    # Bad ratings rejected
    for bad_rating in [0, 6, 4.5, True]:
        bad_r = client.post(
            f"/public/feedback/{token}",
            json={
                "overall_rating": bad_rating,
                "content_rating": 5,
                "speaker_rating": 5,
                "organization_rating": 5,
            },
        )
        assert bad_r.status_code == 422

    # Attempting to pass participant_id is rejected
    with_pid = client.post(
        f"/public/feedback/{token}",
        json={
            "participant_id": 1,
            "overall_rating": 5,
            "content_rating": 5,
            "speaker_rating": 5,
            "organization_rating": 5,
        },
    )
    assert with_pid.status_code == 422

    # Over-length text (>1000 chars) rejected
    too_long = client.post(
        f"/public/feedback/{token}",
        json={
            "overall_rating": 5,
            "content_rating": 5,
            "speaker_rating": 5,
            "organization_rating": 5,
            "comments": "a" * 1001,
        },
    )
    assert too_long.status_code == 422

    # Honeypot filled -> silently accepted with 201, but NOT saved to DB
    hp_resp = client.post(
        f"/public/feedback/{token}",
        json={
            "overall_rating": 1,
            "content_rating": 1,
            "speaker_rating": 1,
            "organization_rating": 1,
            "comments": "Spam bot link",
            "website": "https://spam.example.com",
        },
        headers={"X-Forwarded-For": "203.0.113.55", "User-Agent": "Bot/1.0"},
    )
    assert hp_resp.status_code == 201
    assert hp_resp.json()["accepted"] is True
    assert db_session.query(Feedback).filter(Feedback.workshop_id == w["id"]).count() == 0

    # Valid submission with control characters and formula prefix
    valid_resp = client.post(
        f"/public/feedback/{token}",
        json={
            "overall_rating": 5,
            "content_rating": 4,
            "speaker_rating": 5,
            "organization_rating": 4,
            "would_recommend": True,
            "comments": "Great\x00\x07 workshop!\nVery useful.",
            "highlights": "Hands-on lab\x1b",
            "suggestions": "=More Q&A time",
        },
        headers={"X-Forwarded-For": "203.0.113.99", "User-Agent": "Mozilla/5.0"},
    )
    assert valid_resp.status_code == 201

    saved = db_session.query(Feedback).filter(Feedback.workshop_id == w["id"]).all()
    assert len(saved) == 1
    entry = saved[0]
    assert entry.source == "public_link"
    assert entry.participant_id is None
    assert entry.comments == "Great workshop!\nVery useful."
    assert entry.highlights == "Hands-on lab"
    assert entry.suggestions == "'=More Q&A time"
    # submission_hash is a 64-char hex HMAC, never storing raw IP
    assert entry.submission_hash is not None
    assert len(entry.submission_hash) == 64
    assert "203.0.113.99" not in entry.submission_hash


def test_public_feedback_duplicate_limit_and_rate_limit(client, monkeypatch):
    """Duplicate hash cap and per-IP rate limit both enforce protections cleanly."""
    headers = _register_and_headers(client, "pub_spam@uni.edu")
    w = _create_workshop(client, headers)
    token = w["feedback_token"]

    # Test duplicate limit (max 2 per hash, with high rate limit so duplicate cap triggers first)
    monkeypatch.setenv("PUBLIC_FEEDBACK_MAX_PER_HASH", "2")
    monkeypatch.setenv("RATE_LIMIT_PUBLIC_FEEDBACK_MAX", "20")
    monkeypatch.setenv("FEEDBACK_HASH_SALT", "stage4-test-salt")
    get_settings.cache_clear()
    reset_rate_limits()

    payload = {
        "overall_rating": 5,
        "content_rating": 5,
        "speaker_rating": 5,
        "organization_rating": 5,
        "comments": "Legit submission",
    }
    client_headers = {"X-Forwarded-For": "198.51.100.10", "User-Agent": "BrowserA"}

    assert client.post(f"/public/feedback/{token}", json=payload, headers=client_headers).status_code == 201
    assert client.post(f"/public/feedback/{token}", json=payload, headers=client_headers).status_code == 201
    dup_blocked = client.post(f"/public/feedback/{token}", json=payload, headers=client_headers)
    assert dup_blocked.status_code == 429

    # Different User-Agent from same IP produces a different hash and succeeds
    other_ua = client.post(
        f"/public/feedback/{token}",
        json=payload,
        headers={"X-Forwarded-For": "198.51.100.10", "User-Agent": "BrowserB"},
    )
    assert other_ua.status_code == 201

    # Now test per-IP rate limit (max 2 requests per IP window)
    monkeypatch.setenv("RATE_LIMIT_PUBLIC_FEEDBACK_MAX", "2")
    monkeypatch.setenv("RATE_LIMIT_PUBLIC_FEEDBACK_WINDOW_SECONDS", "60")
    monkeypatch.setenv("PUBLIC_FEEDBACK_MAX_PER_HASH", "10")
    get_settings.cache_clear()
    reset_rate_limits()

    ip_c_headers = {"X-Forwarded-For": "198.51.100.77", "User-Agent": "BrowserC"}
    assert client.post(f"/public/feedback/{token}", json=payload, headers=ip_c_headers).status_code == 201
    assert client.post(f"/public/feedback/{token}", json=payload, headers=ip_c_headers).status_code == 201
    rate_blocked = client.post(f"/public/feedback/{token}", json=payload, headers=ip_c_headers)
    assert rate_blocked.status_code == 429
    assert "Retry-After" in rate_blocked.headers


def test_qr_code_and_token_rotation_with_ownership(client, monkeypatch):
    """QR returns a valid PNG, token rotation invalidates old token, and non-owners receive 404."""
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://eventscribe.example.com")
    get_settings.cache_clear()

    owner_headers = _register_and_headers(client, "qr_owner@uni.edu", "Owner")
    other_headers = _register_and_headers(client, "qr_other@uni.edu", "Other")
    w = _create_workshop(client, owner_headers)
    wid = w["id"]
    old_token = w["feedback_token"]

    # Unauthenticated QR -> 401; non-owner QR -> 404
    assert client.get(f"/workshops/{wid}/feedback-qr").status_code == 401
    assert client.get(f"/workshops/{wid}/feedback-qr", headers=other_headers).status_code == 404

    # Owner QR -> valid PNG image
    qr_resp = client.get(f"/workshops/{wid}/feedback-qr", headers=owner_headers)
    assert qr_resp.status_code == 200
    assert qr_resp.headers["content-type"] == "image/png"
    assert qr_resp.content.startswith(b"\x89PNG\r\n\x1a\n")
    img = Image.open(io.BytesIO(qr_resp.content))
    assert img.format == "PNG"
    assert img.size[0] > 50 and img.size[1] > 50

    # Non-owner token rotation -> 404
    assert (
        client.post(f"/workshops/{wid}/feedback-token/rotate", headers=other_headers).status_code
        == 404
    )

    # Owner token rotation -> new token works, old token immediately returns 404
    rot_resp = client.post(
        f"/workshops/{wid}/feedback-token/rotate", headers=owner_headers
    )
    assert rot_resp.status_code == 200
    new_token = rot_resp.json()["feedback_token"]
    assert new_token != old_token

    assert client.get(f"/public/feedback/{old_token}").status_code == 404
    assert (
        client.post(
            f"/public/feedback/{old_token}",
            json={
                "overall_rating": 5,
                "content_rating": 5,
                "speaker_rating": 5,
                "organization_rating": 5,
            },
        ).status_code
        == 404
    )

    assert client.get(f"/public/feedback/{new_token}").status_code == 200
    assert (
        client.post(
            f"/public/feedback/{new_token}",
            json={
                "overall_rating": 5,
                "content_rating": 5,
                "speaker_rating": 5,
                "organization_rating": 5,
            },
        ).status_code
        == 201
    )
