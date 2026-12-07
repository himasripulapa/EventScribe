"""Stage 1 tests: config, SQLAlchemy models/cascades, auth, JWT expiry, and X-Forwarded-For rate limiting."""

from datetime import datetime, timedelta, timezone

import jwt
from pydantic import ValidationError
import pytest
from sqlalchemy import inspect

from app.core.config import Settings, get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import (
    Feedback,
    Participant,
    Report,
    Session as WorkshopSession,
    Speaker,
    UploadedDocument,
    User,
    Workshop,
)


def test_jwt_secret_is_required_without_default(monkeypatch):
    """Settings must fail if JWT_SECRET is missing or blank."""
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)

    monkeypatch.setenv("JWT_SECRET", "   ")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_access_token_expiry_configured_from_env(monkeypatch):
    """ACCESS_TOKEN_EXPIRE_MINUTES defaults to 60 and honors env override."""
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-1234567890")
    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    default_settings = Settings(_env_file=None)
    assert default_settings.ACCESS_TOKEN_EXPIRE_MINUTES == 60

    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    get_settings.cache_clear()
    custom_settings = get_settings()
    assert custom_settings.ACCESS_TOKEN_EXPIRE_MINUTES == 15

    token = create_access_token(subject=42)
    decoded = jwt.decode(
        token,
        custom_settings.JWT_SECRET,
        algorithms=[custom_settings.JWT_ALGORITHM],
    )
    assert decoded["sub"] == "42"
    exp_diff = decoded["exp"] - decoded["iat"]
    assert exp_diff == 15 * 60
    get_settings.cache_clear()


def test_password_hashing_and_min_length():
    """Passwords shorter than minimum length are rejected; valid hashes verify cleanly."""
    with pytest.raises(ValueError):
        hash_password("short")

    hashed = hash_password("StrongPass123!")
    assert hashed != "StrongPass123!"
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_all_tables_and_cascade_deletes(db_session):
    """All 8 tables exist and cascade/set-null foreign key rules work in SQLite."""
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert {
        "users",
        "workshops",
        "speakers",
        "sessions",
        "participants",
        "feedback",
        "uploaded_documents",
        "reports",
    }.issubset(tables)

    user = User(
        email="owner@example.edu",
        full_name="Dr. Ada Lovelace",
        organization="CS Dept",
        hashed_password=hash_password("SecurePass123!"),
    )
    db_session.add(user)
    db_session.flush()

    now = datetime.now(timezone.utc)
    workshop = Workshop(
        owner_id=user.id,
        title="Applied AI Workshop",
        start_date=now,
        end_date=now + timedelta(hours=6),
    )
    db_session.add(workshop)
    db_session.flush()

    speaker = Speaker(workshop_id=workshop.id, name="Prof. Turing")
    participant = Participant(
        workshop_id=workshop.id,
        full_name="Grace Hopper",
        email="grace@example.edu",
        registered=True,
        attended=True,
    )
    db_session.add_all([speaker, participant])
    db_session.flush()

    session_item = WorkshopSession(
        workshop_id=workshop.id,
        speaker_id=speaker.id,
        title="Keynote",
        start_time=now,
        end_time=now + timedelta(hours=1),
    )
    feedback = Feedback(
        workshop_id=workshop.id,
        participant_id=participant.id,
        overall_rating=5,
        content_rating=5,
        speaker_rating=5,
        organization_rating=4,
        comments="Great hands-on lab!",
    )
    doc = UploadedDocument(
        workshop_id=workshop.id,
        original_filename="brochure.txt",
        content_type="text/plain",
        file_size_bytes=120,
        extracted_text="Workshop syllabus details",
        char_count=25,
    )
    report = Report(
        workshop_id=workshop.id,
        version=1,
        title="Applied AI Workshop Report",
        sections={"executive_summary": "Summary"},
        stats_snapshot={"registered_count": 1},
    )
    db_session.add_all([session_item, feedback, doc, report])
    db_session.commit()

    # Deleting speaker sets Session.speaker_id to NULL rather than deleting session
    db_session.delete(speaker)
    db_session.commit()
    db_session.refresh(session_item)
    assert session_item.speaker_id is None

    # Deleting participant sets Feedback.participant_id to NULL
    db_session.delete(participant)
    db_session.commit()
    db_session.refresh(feedback)
    assert feedback.participant_id is None

    # Deleting user cascades to workshop and all child rows
    db_session.delete(user)
    db_session.commit()
    assert db_session.query(Workshop).count() == 0
    assert db_session.query(WorkshopSession).count() == 0
    assert db_session.query(Feedback).count() == 0
    assert db_session.query(UploadedDocument).count() == 0
    assert db_session.query(Report).count() == 0


def test_health_endpoint(client):
    """Health check returns 200 OK."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_login_and_me_flow(client):
    """Organizer can register, prevent duplicate emails, login, and query /auth/me."""
    # Short password rejected
    bad_pw = client.post(
        "/auth/register",
        json={
            "email": "organizer@uni.edu",
            "full_name": "Organizer One",
            "password": "123",
        },
    )
    assert bad_pw.status_code == 422

    # Valid registration
    reg = client.post(
        "/auth/register",
        json={
            "email": "Organizer@Uni.edu",
            "full_name": "Organizer One",
            "organization": "School of Engineering",
            "password": "StrongPassword1!",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["token_type"] == "bearer"
    assert data["expires_in_minutes"] == 60
    assert data["user"]["email"] == "organizer@uni.edu"
    assert "hashed_password" not in data["user"]

    # Duplicate email rejected (case-insensitive)
    dup = client.post(
        "/auth/register",
        json={
            "email": "organizer@uni.edu",
            "full_name": "Duplicate",
            "password": "StrongPassword1!",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/auth/login",
        json={"email": "organizer@uni.edu", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login = client.post(
        "/auth/login",
        json={"email": "ORGANIZER@uni.edu", "password": "StrongPassword1!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    # Unauthenticated /auth/me rejected
    assert client.get("/auth/me").status_code == 401

    # Invalid token rejected
    assert (
        client.get("/auth/me", headers={"Authorization": "Bearer not.a.token"}).status_code
        == 401
    )

    # Authenticated /auth/me succeeds
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "organizer@uni.edu"
    assert me.json()["organization"] == "School of Engineering"


def test_login_rate_limit_uses_x_forwarded_for(client, monkeypatch):
    """Login rate limiter keys by X-Forwarded-For IP so proxy clients are isolated."""
    monkeypatch.setenv("RATE_LIMIT_LOGIN_MAX", "2")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_WINDOW_SECONDS", "60")
    get_settings.cache_clear()

    client.post(
        "/auth/register",
        json={
            "email": "ratelimit@uni.edu",
            "full_name": "Rate Limit User",
            "password": "StrongPassword1!",
        },
    )

    # 2 attempts from IP 203.0.113.10 allowed, 3rd blocked with 429
    headers_ip_a = {"X-Forwarded-For": "203.0.113.10, 10.0.0.1"}
    r1 = client.post(
        "/auth/login",
        json={"email": "ratelimit@uni.edu", "password": "wrong"},
        headers=headers_ip_a,
    )
    r2 = client.post(
        "/auth/login",
        json={"email": "ratelimit@uni.edu", "password": "wrong"},
        headers=headers_ip_a,
    )
    r3 = client.post(
        "/auth/login",
        json={"email": "ratelimit@uni.edu", "password": "wrong"},
        headers=headers_ip_a,
    )
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers

    # Different client IP in X-Forwarded-For is still allowed
    headers_ip_b = {"X-Forwarded-For": "198.51.100.25"}
    r_other_ip = client.post(
        "/auth/login",
        json={"email": "ratelimit@uni.edu", "password": "StrongPassword1!"},
        headers=headers_ip_b,
    )
    assert r_other_ip.status_code == 200


def test_sqlite_db_path_placeholder_rejection_and_seed_demo_flag(monkeypatch, tmp_path):
    """Config supports SQLITE_DB_PATH, rejects placeholders, and honors SEED_DEMO lifespan flag."""
    from fastapi.testclient import TestClient
    from app.main import create_app
    import scripts.seed_demo_data as seed_mod

    monkeypatch.setenv("JWT_SECRET", "replace-with-a-long-random-secret-key")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)

    monkeypatch.setenv("JWT_SECRET", "valid-32-character-unit-test-secret-key")
    monkeypatch.setenv("FEEDBACK_HASH_SALT", "replace-with-a-random-feedback-salt")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)

    nested_db = tmp_path / "disk" / "eventscribe.db"
    monkeypatch.setenv("FEEDBACK_HASH_SALT", "valid-feedback-hash-salt-for-tests")
    monkeypatch.setenv("SQLITE_DB_PATH", str(nested_db))
    monkeypatch.setenv("SEED_DEMO", "false")
    s = Settings(_env_file=None)
    assert s.effective_database_url == f"sqlite:///{nested_db.as_posix()}"
    assert s.SEED_DEMO is False

    seed_calls = []
    monkeypatch.setattr(seed_mod, "seed_demo", lambda: seed_calls.append("called") or 0)
    monkeypatch.setattr("app.main.init_db", lambda: None)

    get_settings.cache_clear()
    with TestClient(create_app()):
        pass
    assert seed_calls == []

    monkeypatch.setenv("SEED_DEMO", "true")
    get_settings.cache_clear()
    with TestClient(create_app()):
        pass
    assert seed_calls == ["called"]
    get_settings.cache_clear()
